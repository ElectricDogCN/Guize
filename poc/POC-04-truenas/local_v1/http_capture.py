"""Read a single registered object from the disposable local OpenList process."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from urllib.parse import unquote, urlsplit

from native_capture import ActionTiming, digest


def check_fixture_url(url: str) -> None:
    origin = urlsplit(url)
    if (origin.scheme, origin.hostname) != ("http", "127.0.0.1") or not origin.port:
        raise ValueError("Expected the disposable loopback OpenList origin")
    if origin.username is not None or origin.password is not None or origin.query or origin.fragment:
        raise ValueError("Expected an object URL without credentials, query or fragment")
    path = unquote(origin.path, errors="strict")
    components = path.split("/")
    if (components[:2] != ["", "dav"] or len(components) < 3 or "\\" in path
            or any(part in {"", ".", ".."} for part in components[2:])):
        raise ValueError("Expected a registered WebDAV fixture object")


def curl_read(args, identity: dict, credential: dict):
    if {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise ValueError("The fixture HTTP client requires the loopback-only lab")
    check_fixture_url(args.url)
    if (identity["objectURL"], identity["authRef"], credential["ref"]) != (
        args.url, args.credential_ref, args.credential_ref,
    ):
        raise ValueError("The request and ephemeral credential references must match")
    operation = identity["requestId"]
    basic = credential.get("basic")
    if operation == "missing_auth":
        if basic is not None or args.credential_ref is not None:
            raise ValueError("The missing credential control must send no authorization header")
    elif not isinstance(basic, str) or not re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", basic):
        raise ValueError("Invalid ephemeral Basic credential bytes")
    if args.body.suffix != ".body" or args.headers != args.body.with_suffix(".headers"):
        raise ValueError("Use distinct retained headers and body for the request")
    if (args.headers.parent != args.request.parent or args.headers.exists() or args.body.exists()
            or args.headers.is_symlink() or args.body.is_symlink()):
        raise ValueError("Native outputs must be fresh files beside the registered request")
    service_pid = int(credential["servicePid"])
    if service_pid < 1:
        raise ValueError("Invalid fixture service process identity")
    os.kill(service_pid, 0)

    timeout = args.recovery_timeout if operation == "recovery:1" else args.timeout
    argv = [
        "/usr/bin/curl", "-q", "--config", "-", "--noproxy", "*", "--proto", "=http",
        "--silent", "--show-error", "--max-time", str(timeout), "--dump-header", str(args.headers),
        "--output", str(args.body), "--max-filesize", str(args.fixture_bytes), "--write-out", "%{http_code}\n",
    ]
    ranges = {"bounded": "0-7", "suffix": "-4", "unsatisfiable": f"{args.fixture_bytes}-"}
    if operation in ranges:
        argv.extend(("--range", ranges[operation]))
    if operation in {"recovery:1", "concurrent_a", "concurrent_b"}:
        argv.extend(("--limit-rate", str(args.held_read_bytes_per_second)))
    argv.append(args.url)
    configuration = f'header = "Authorization: Basic {basic}"\n'.encode("ascii") if basic else b""
    timing = ActionTiming()
    response = subprocess.run(argv, input=configuration, capture_output=True, timeout=timeout + 3)
    timing.finish()
    sys.stderr.buffer.write(response.stderr)
    for artifact in (args.headers, args.body):
        if not artifact.exists():
            with artifact.open("xb"):
                pass
    status = int(response.stdout.strip())
    return response.returncode, {
        "requestRef": args.request.as_posix(),
        "headersRef": args.headers.as_posix(),
        "responseRef": args.body.as_posix(),
        "responseSha256": digest(args.body),
        "responseBytes": args.body.stat().st_size,
        "serverProcessId": str(service_pid) if status else None,
        "statusCode": status,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--recovery-timeout", type=int, default=2)
    parser.add_argument("--held-read-bytes-per-second", type=int, default=1048576)
    parser.add_argument("--fixture-bytes", type=int, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--credential-ref")
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--headers", type=Path, required=True)
    parser.add_argument("--body", type=Path, required=True)
    args = parser.parse_args()
    if min(args.timeout, args.recovery_timeout, args.held_read_bytes_per_second) < 1 or args.fixture_bytes < 32:
        parser.error("The read budget, held read rate and fixture size are out of bounds")
    identity = json.loads(args.request.read_bytes())
    code, details = curl_read(args, identity, json.load(sys.stdin))
    print(json.dumps({
        "schemaVersion": 1,
        "kind": "local_storage_runtime_result",
        "operationId": identity["requestId"],
        "processId": str(os.getpid()),
        "exitCode": code,
        "details": details,
    }))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
