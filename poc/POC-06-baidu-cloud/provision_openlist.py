"""Provision a fresh loopback OpenList process for the POC-006 synthetic samples."""

from argparse import ArgumentParser
from contextlib import contextmanager
from datetime import datetime, timezone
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
import sys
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


def stop_server(server):
    if server is not None and server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)


@contextmanager
def configure_server(binary: Path, scratch: Path, data: Path, port: int, admin: dict, *, headless: bool = False):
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
        if headless:
            frontend = scratch / "headless"
            frontend.mkdir(mode=0o700)
            (frontend / "index.html").write_text("<!doctype html><title>POC-006 fixture</title>\n", encoding="utf-8")
            settings.update(cdn="", dist_dir=str(frontend))
        config.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        with (scratch / "openlist.stdout").open("xb") as stdout, (scratch / "openlist.stderr").open("xb") as stderr:
            server = subprocess.Popen([str(binary), "server", "--data", str(data)], cwd=scratch,
                                      stdout=stdout, stderr=stderr, start_new_session=True)
            wait_ready(port, server)
            yield server
    except BaseException:
        stop_server(server)
        raise


def new_reader_rotation(port: int, token: str, registered: dict, server: subprocess.Popen):
    """Return a one-use operation for the existing synthetic read-only principal."""
    identity = {key: registered[key] for key in ("id", "username", "base_path", "role", "permission", "disabled")}
    if (type(identity["id"]) is not int or identity["id"] < 1
            or (identity["username"], identity["base_path"], identity["role"], identity["permission"], identity["disabled"])
            != ("poc006-source-reader", "/poc006", 0, 256, False)):
        raise ValueError("Credential rotation requires the original fixture reader")
    attempted = False

    def rotate():
        nonlocal attempted
        if attempted or server.poll() is not None:
            raise RuntimeError("The fixture reader rotation may run once while the owned server is active")
        attempted = True
        route = f'/api/admin/user/get?id={identity["id"]}'
        before = api(port, route, token=token)
        if any(before.get(key) != value for key, value in identity.items()):
            raise RuntimeError("The original read-only fixture identity changed before rotation")
        started = datetime.now(timezone.utc)
        replacement = "guize_" + secrets.token_urlsafe(32)
        api(port, "/api/admin/user/update", {**identity, "password": replacement}, token=token)
        after = api(port, route, token=token)
        if any(after.get(key) != value for key, value in identity.items()):
            raise RuntimeError("Credential rotation changed the read-only fixture identity")
        return {
            "kind": "fixture_reader_credential_rotation",
            "principal": identity["username"],
            "previousCredentialRef": "secretref_poc006_reader",
            "startedAt": started.isoformat().replace("+00:00", "Z"),
            "finishedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "readerPermissionsPreserved": True,
        }

    return rotate


@contextmanager
def provision_fixture(binary: Path, binary_sha256: str, manifest: Path, manifest_sha256: str,
                      scratch: Path, port: int, *, directory_listing: bool = False, headless: bool = False):
    binary = binary.resolve(strict=True)
    scratch = scratch.resolve()
    if not scratch.name.startswith("guize-poc006-") or scratch.exists() or not 1024 <= port <= 65535:
        raise ValueError("Use a new isolated scratch directory and a local test port")
    if headless and (sys.platform != "linux" or {name for _, name in socket.if_nameindex()} != {"lo"}):
        raise ValueError("The integrated fixture requires a private Linux loopback namespace")
    if digest(binary) != binary_sha256:
        raise ValueError("OpenList executable differs from the pinned Linux build")
    samples = load_samples(manifest.resolve(strict=True), manifest_sha256)
    with socket.socket() as port_check:
        port_check.bind(("127.0.0.1", port))
    scratch.mkdir(mode=0o700)
    data = scratch / "data"
    data.mkdir(mode=0o700)
    mount = scratch / "mount"
    fixture = mount / "fixture"
    fixture.mkdir(parents=True)
    for path, _ in samples:
        copy2(path, fixture / path.name)
    if directory_listing:
        provision_directory_listing(mount, samples)

    admin = {"username": "admin", "password": "guize_" + secrets.token_urlsafe(32)}
    reader = {"username": "poc006-source-reader", "password": "guize_" + secrets.token_urlsafe(32)}
    with configure_server(binary, scratch, data, port, admin, headless=headless) as server:
        token = api(port, "/api/auth/login", admin)["token"]
        users = api(port, "/api/admin/user/list", token=token)["content"]
        if not next(user for user in users if user["username"] == "guest")["disabled"]:
            raise RuntimeError("Guest access must be disabled in the isolated OpenList process")
        mount_path = "/poc006"
        api(port, "/api/admin/storage/create", {
            "mount_path": mount_path, "driver": "Local", "order": 0, "cache_expiration": 0,
            "webdav_policy": "native_proxy", "enable_sign": False, "disable_proxy_sign": False, "disabled": False,
            "remark": "POC-006 synthetic loopback source",
            "addition": json.dumps({"root_folder_path": str(mount), "thumbnail": False, "show_hidden": False,
                                    "directory_size": False, "recycle_bin_path": str(scratch / "recycle")}),
        }, token=token)
        api(port, "/api/admin/user/create", {
            **reader, "base_path": mount_path, "role": 0, "permission": 256, "disabled": False,
        }, token=token)
        users = api(port, "/api/admin/user/list", token=token)["content"]
        registered = next(user for user in users if user["username"] == reader["username"])
        if (registered["role"], registered["base_path"], registered["permission"], registered["disabled"]) != (
                0, mount_path, 256, False):
            raise RuntimeError("The live fixture reader has unexpected access")
        descriptor = os.open(scratch / "reader.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(reader, output)
        result = {"pid": server.pid, "scope": "GENERIC_OPENLIST_SANDBOX",
                  "source": f"http://127.0.0.1:{port}/dav/fixture/",
                  "binarySha256": binary_sha256, "manifestSha256": manifest_sha256,
                  "syntheticSampleIds": [row["id"] for _, row in samples], "experimentStarted": False}
        if directory_listing:
            result["directoryListingPath"] = DIRECTORY_LISTING_PATH
        (scratch / "service.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        rotate_reader = new_reader_rotation(port, token, registered, server) if headless else None
        try:
            yield result, rotate_reader
        finally:
            if headless:
                stop_server(server)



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
    try:
        with provision_fixture(args.binary, args.binary_sha256, args.manifest, args.manifest_sha256,
                               args.scratch, args.port, directory_listing=args.directory_listing) as (receipt, _):
            print(json.dumps(receipt))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
