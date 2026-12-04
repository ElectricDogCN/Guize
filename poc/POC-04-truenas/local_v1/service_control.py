"""Observe start and stop of the one locally owned fixture OpenList process."""

from argparse import ArgumentParser
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import socket
from socketserver import StreamRequestHandler, UnixStreamServer
import subprocess
from threading import Thread
from urllib.parse import quote, urlsplit

from file_actions import fixture_path
from http_capture import check_fixture_url
from native_capture import ActionTiming, digest


def fixture_dav_path(volume: Path, mount: Path, live_path: str) -> str:
    live = fixture_path(volume, live_path, must_exist=True)
    if not live.is_file() or not live.is_relative_to(mount):
        raise ValueError("The approved live fixture must be a file inside the served source directory")
    return "/dav/" + quote(live.relative_to(mount).as_posix(), safe="/")


class FixtureService:
    def __init__(self, root: Path, settings: dict, provisioner):
        if {name for _, name in socket.if_nameindex()} != {"lo"}:
            raise ValueError("OpenList must run inside the private loopback namespace")
        self.provisioner = provisioner
        url = settings["objectURL"]
        check_fixture_url(url)
        origin = urlsplit(url)
        self.port = origin.port
        self.origin = f"{origin.scheme}://{origin.netloc}"
        volume = fixture_path(root, settings["volumeDirectory"], must_exist=True)
        self.mount = fixture_path(root, settings["openListMountDirectory"], must_exist=True)
        if not self.mount.is_relative_to(volume) or self.mount == volume:
            raise ValueError("Only the source directory inside the bounded volume may be served")
        self.mount_path = settings["mountPath"]
        if origin.path != fixture_dav_path(volume, self.mount, settings["livePath"]):
            raise ValueError("The URL must be the fixture path relative to the approved WebDAV reader root")
        binary = Path(settings["openListBinary"]).resolve(strict=True)
        self.build = settings["openListBuild"]
        if digest(binary) != self.build:
            raise ValueError("The local OpenList executable differs from the approved build")
        self.data = root / "openlist"
        self.argv = [str(binary), "server", "--data", str(self.data)]
        dist = self.data / "dist"
        dist.mkdir(mode=0o700, parents=True)
        (dist / "index.html").write_text("<!doctype html><title>POC-004</title>\n", encoding="utf-8")
        config = {
            "force": True, "site_url": self.origin, "cdn": "", "dist_dir": str(dist),
            "log": {"enable": False}, "last_launched_version": "v4.2.6",
            "scheme": {"address": "127.0.0.1", "http_port": self.port, "https_port": -1, "force_https": False},
        }
        (self.data / "config.json").write_text(json.dumps(config), encoding="utf-8")
        self.process = None
        self.start_count = 0
        self.admin_password = secrets.token_urlsafe(32)
        self.reader = {"username": "poc004-window-reader", "password": secrets.token_urlsafe(32)}

    def start(self, build: str) -> dict:
        if self.process is not None or build != self.build or self.start_count >= 2:
            raise ValueError("The disposable OpenList only permits its initial start and one observed restart")
        with socket.socket() as port:
            port.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            port.bind(("127.0.0.1", self.port))
        env = dict(os.environ, OPENLIST_ADMIN_PASSWORD=self.admin_password)
        self.start_count += 1
        with (self.data / f"instance-{self.start_count}.log").open("xb") as log:
            self.process = subprocess.Popen(self.argv, cwd=self.data, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            self.provisioner.wait_ready(self.port, self.process)
            if self.start_count == 1:
                self.register_reader()
        except BaseException:
            self.close()
            raise
        return {"serviceProcessId": str(self.process.pid), "serviceCommandArgs": self.argv,
                "serviceBuild": self.build, "listeningOrigin": self.origin, "alive": self.process.poll() is None}

    def register_reader(self) -> None:
        api = self.provisioner.api
        token = api(self.port, "/api/auth/login", {"username": "admin", "password": self.admin_password})["token"]
        users = api(self.port, "/api/admin/user/list", token=token)["content"]
        if not next(user for user in users if user["username"] == "guest")["disabled"]:
            raise ValueError("Guest access must be disabled in the disposable fixture")
        api(self.port, "/api/admin/storage/create", {
            "mount_path": self.mount_path, "driver": "Local", "order": 0, "cache_expiration": 0,
            "webdav_policy": "native_proxy", "enable_sign": False, "disable_proxy_sign": False,
            "disabled": False, "remark": "POC-004 synthetic loopback source",
            "addition": json.dumps({"root_folder_path": str(self.mount), "thumbnail": False,
                                    "show_hidden": False, "directory_size": False}),
        }, token=token)
        api(self.port, "/api/admin/user/create", {
            **self.reader, "base_path": self.mount_path, "role": 0, "permission": 256, "disabled": False,
        }, token=token)

    def credential(self, reference: str | None, *, invalid: bool = False) -> bytes:
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError("The disposable OpenList is unavailable")
        basic = None
        if reference is not None:
            password = secrets.token_urlsafe(32) if invalid else self.reader["password"]
            basic = base64.b64encode(f'{self.reader["username"]}:{password}'.encode()).decode()
        return json.dumps({"ref": reference, "basic": basic, "servicePid": str(self.process.pid)}).encode()

    def stop(self, pid: str) -> dict:
        server = self.process
        if server is None or str(server.pid) != pid or server.poll() is not None:
            raise ValueError("The requested process is not the currently owned fixture service")
        self.close()
        with socket.socket() as connection:
            connection.settimeout(0.5)
            if connection.connect_ex(("127.0.0.1", self.port)) == 0:
                raise RuntimeError("The closed fixture port still accepts connections")
        return {"serviceProcessId": pid, "aliveBefore": True, "aliveAfter": False,
                "remainingProcessIds": [], "serviceExitCode": server.returncode}

    def close(self) -> None:
        if self.process is not None:
            self.provisioner.stop_server(self.process)
            self.process = None


@contextmanager
def control_socket(path: Path, service: FixtureService):
    class Handler(StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(5)
            try:
                request = json.loads(self.rfile.readline(4097))
                verb = request["verb"]
                if verb == "start":
                    result = service.start(request["build"])
                elif verb == "stop":
                    result = service.stop(request["pid"])
                else:
                    raise ValueError("Unexpected disposable service command")
            except (KeyError, ValueError, RuntimeError, OSError):
                result = {"error": "The owned service did not complete the requested control operation"}
            self.wfile.write(json.dumps(result).encode() + b"\n")

    with UnixStreamServer(str(path), Handler) as server:
        path.chmod(0o600)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()
            path.unlink()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--socket", type=Path, required=True)
    commands = parser.add_subparsers(dest="verb", required=True)
    commands.add_parser("start").add_argument("--service-build", required=True)
    commands.add_parser("stop").add_argument("--pid", required=True)
    args = parser.parse_args()
    if not args.socket.is_socket() or args.socket.stat().st_uid != os.getuid():
        raise ValueError("Expected the owner-only disposable control socket")
    request = {"verb": args.verb}
    if args.verb == "start":
        request["build"] = args.service_build
    else:
        request["pid"] = args.pid
    timing = ActionTiming()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(35)
        connection.connect(str(args.socket))
        connection.sendall(json.dumps(request).encode() + b"\n")
        with connection.makefile("rb") as response:
            details = json.loads(response.readline(4097))
    if "error" in details:
        raise RuntimeError(details["error"])
    finished = timing.finish()
    if args.verb == "start":
        details["serviceStartedAt"] = timing.started_at
    else:
        details["serviceExitObservedAt"] = finished
    print(json.dumps({"schemaVersion": 1, "kind": "local_storage_runtime_result", "operationId": "service_" + args.verb,
                      "processId": str(os.getpid()), "exitCode": 0, "details": details}))


if __name__ == "__main__":
    main()
