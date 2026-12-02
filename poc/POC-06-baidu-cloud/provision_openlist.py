"""Provision a fresh loopback OpenList process for the POC-006 synthetic samples."""

from argparse import ArgumentParser
from contextlib import contextmanager
from datetime import datetime
from hashlib import file_digest, sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import secrets
from shutil import copy2
import socket
import subprocess
from time import monotonic, sleep


DIRECTORY_LISTING_PATH = "/fixture-pagination"
DIRECTORY_NAMES = ("sample-a", "sample-b")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_samples(manifest: Path, expected: str) -> tuple[tuple[Path, dict], ...]:
    raw = manifest.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Synthetic fixture inventory differs from the pinned input")
    document = json.loads(raw)
    if (document["taskId"], document["scope"]) != ("POC-006", "GENERIC_OPENLIST_SANDBOX"):
        raise ValueError("Synthetic fixture inventory has the wrong POC scope")
    samples = []
    seen = set()
    for row in document["fixtures"]:
        name = row["path"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,63}", name) or name in seen or row["classification"] != "synthetic":
            raise ValueError("Expected uniquely identified direct synthetic fixture files")
        path = manifest.parent / "fixture-source" / name
        if path.is_symlink() or path.stat().st_size != row["byteCount"] or digest(path) != row["sha256"]:
            raise ValueError("Synthetic fixture file differs from the pinned bytes")
        seen.add(name)
        samples.append((path, row))
    if len(samples) != 2:
        raise ValueError("This fixture uses two fixed objects for the listing and deletion checks")
    return tuple(samples)


def provision_directory_listing(mount: Path, samples: tuple[tuple[Path, dict], ...]) -> None:
    listing = mount / DIRECTORY_LISTING_PATH.lstrip("/")
    for name, (source, row) in zip(DIRECTORY_NAMES, samples, strict=True):
        directory = listing / name
        directory.mkdir(parents=True)
        copy2(source, directory / source.name)
        fixed_time = datetime.fromisoformat(row["mtimeUtc"]).timestamp()
        os.utime(directory, (fixed_time, fixed_time))


def request(port: int, method: str, route: str, payload=None, token: str | None = None) -> tuple[int, bytes]:
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    if token:
        headers["Authorization"] = token
    body = json.dumps(payload).encode() if payload is not None else None
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, route, body, headers)
        with connection.getresponse() as response:
            data = response.read(1_048_577)
            if len(data) > 1_048_576:
                raise ValueError("OpenList setup response exceeds the sandbox limit")
            return response.status, data
    finally:
        connection.close()


def api(port: int, route: str, payload=None, token: str | None = None):
    status, raw = request(port, "POST" if payload is not None else "GET", route, payload, token)
    result = json.loads(raw)
    if status != 200 or result["code"] != 200:
        raise RuntimeError(f"OpenList could not configure the isolated resource at {route}")
    return result.get("data")


def wait_ready(port: int, server: subprocess.Popen):
    deadline = monotonic() + 20
    while monotonic() < deadline and server.poll() is None:
        try:
            status, body = request(port, "GET", "/ping")
            if status == 200 and body.strip() == b"pong":
                return
        except OSError:
            pass
        sleep(0.1)
    raise RuntimeError("The isolated OpenList process did not become ready")


@contextmanager
def configure_server(binary: Path, scratch: Path, data: Path, port: int, admin: dict):
    server = None
    try:
        subprocess.run([str(binary), "admin", "set", admin["password"], "--data", str(data)],
                       capture_output=True, timeout=30, check=True)
        config = data / "config.json"
        settings = json.loads(config.read_bytes())
        settings.update(force=True, site_url=f"http://127.0.0.1:{port}", tls_insecure_skip_verify=False,
                        temp_dir=str(data / "temp"), bleve_dir=str(data / "bleve"))
        settings["scheme"].update(address="127.0.0.1", http_port=port, https_port=-1, force_https=False)
        settings["database"]["db_file"] = str(data / "data.db")
        for protocol in ("s3", "ftp", "sftp", "mcp"):
            if protocol in settings:
                settings[protocol]["enable"] = False
        settings["log"]["enable"] = False
        config.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        with (scratch / "openlist.stdout").open("xb") as stdout, (scratch / "openlist.stderr").open("xb") as stderr:
            server = subprocess.Popen([str(binary), "server", "--data", str(data)], cwd=scratch,
                                      stdout=stdout, stderr=stderr, start_new_session=True)
            wait_ready(port, server)
            yield server
    except BaseException:
        if server and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        raise


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--binary-sha256", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--port", type=int, default=15626)
    parser.add_argument("--directory-listing", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    binary = args.binary.resolve(strict=True)
    scratch = args.scratch.resolve()
    if not scratch.name.startswith("guize-poc006-") or scratch.exists() or not 1024 <= args.port <= 65535:
        parser.error("Use a new isolated scratch directory and a local test port")
    if digest(binary) != args.binary_sha256:
        raise ValueError("OpenList executable differs from the official pinned Linux build")
    samples = load_samples(args.manifest.resolve(strict=True), args.manifest_sha256)
    with socket.socket() as port_check:
        port_check.bind(("127.0.0.1", args.port))
    scratch.mkdir(mode=0o700)
    data = scratch / "data"
    data.mkdir(mode=0o700)
    mount = scratch / "mount"
    fixture = mount / "fixture"
    fixture.mkdir(parents=True)
    for path, _ in samples:
        copy2(path, fixture / path.name)
    if args.directory_listing:
        provision_directory_listing(mount, samples)

    admin = {"username": "admin", "password": "guize_" + secrets.token_urlsafe(32)}
    reader = {"username": "poc006-source-reader", "password": "guize_" + secrets.token_urlsafe(32)}
    with configure_server(binary, scratch, data, args.port, admin) as server:
        token = api(args.port, "/api/auth/login", admin)["token"]
        users = api(args.port, "/api/admin/user/list", token=token)["content"]
        if not next(user for user in users if user["username"] == "guest")["disabled"]:
            raise RuntimeError("Guest access must be disabled in the isolated OpenList process")
        mount_path = "/poc006"
        api(args.port, "/api/admin/storage/create", {
            "mount_path": mount_path, "driver": "Local", "order": 0, "cache_expiration": 0,
            "webdav_policy": "native_proxy", "enable_sign": False, "disable_proxy_sign": False, "disabled": False,
            "remark": "POC-006 synthetic loopback source",
            "addition": json.dumps({"root_folder_path": str(mount), "thumbnail": False, "show_hidden": False,
                                    "directory_size": False, "recycle_bin_path": str(scratch / "recycle")}),
        }, token=token)
        api(args.port, "/api/admin/user/create", {
            **reader, "base_path": mount_path, "role": 0, "permission": 256, "disabled": False,
        }, token=token)
        users = api(args.port, "/api/admin/user/list", token=token)["content"]
        registered = next(user for user in users if user["username"] == reader["username"])
        if (registered["role"], registered["base_path"], registered["permission"], registered["disabled"]) != (
                0, mount_path, 256, False):
            raise RuntimeError("The live fixture reader has unexpected access")
        (scratch / "reader.json").write_text(json.dumps(reader), encoding="utf-8")
        result = {"pid": server.pid, "scope": "GENERIC_OPENLIST_SANDBOX",
                  "source": f"http://127.0.0.1:{args.port}/dav/fixture/",
                  "binarySha256": args.binary_sha256, "manifestSha256": args.manifest_sha256,
                  "syntheticSampleIds": [row["id"] for _, row in samples], "experimentStarted": False}
        if args.directory_listing:
            result["directoryListingPath"] = DIRECTORY_LISTING_PATH
        (scratch / "service.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))


if __name__ == "__main__":
    main()
