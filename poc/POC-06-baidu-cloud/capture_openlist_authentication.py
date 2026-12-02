"""Capture one ordinary authentication response for a fixed OpenList lab fixture."""

from argparse import ArgumentParser
from base64 import b64encode
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import socket
import sys
import time


REPOSITORY = Path(__file__).resolve().parents[2]
SCOPE = "GENERIC_OPENLIST_SANDBOX"
FIXTURE_PATH = "/dav/fixture/listing-a.bin"
FIXTURE_MANIFEST = "788d63d4e97b77dcbebcd2e1ecf96af6d0ffc80430ac011064e61799cad3b83b"
SAMPLE_DIGEST = "a60b8750a30e9a37aab59cccf34ff0aeb601c27ed8deeeb9e07e1613bb643258"
PRINCIPAL = "poc006-source-reader"
AUTH_REFS = {"authenticated": "secretref_poc006_reader", "invalid_auth_denied": "secretref_poc006_invalid_fixture",
             "anonymous_denied": None}
FIXED_HEADER_VALUES = {
    "accept-ranges": {"bytes"},
    "cache-control": {"no-cache", "no-store", "no-cache, no-store, max-age=0, must-revalidate"},
    "connection": {"close"},
    "content-type": {"application/octet-stream", "application/json", "application/json; charset=utf-8",
                     "text/plain; charset=utf-8"},
    "transfer-encoding": {"chunked"},
    "www-authenticate": {'Basic realm="openlist"'},
}
MAX_WIRE = 65536 + 32768


def tick() -> int:
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC)


def clock_anchor() -> dict:
    before = tick()
    wall = time.time_ns()
    after = tick()
    if not 0 <= after - before <= 50000:
        raise RuntimeError("Could not establish a bounded local clock anchor")
    return {"monotonicBeforeNs": before, "utcNs": wall, "monotonicAfterNs": after}


def mapped_utc(anchor: dict, observed_tick: int) -> str:
    middle = (anchor["monotonicBeforeNs"] + anchor["monotonicAfterNs"]) // 2
    micros = (anchor["utcNs"] + observed_tick - middle + 500) // 1000
    seconds, microsecond = divmod(micros, 1_000_000)
    return datetime.fromtimestamp(seconds, tz=timezone.utc).replace(microsecond=microsecond).isoformat().replace("+00:00", "Z")


def receive(port: int, trace_id: str, authorization: str | None) -> bytes:
    request = (f"GET {FIXTURE_PATH} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
               f"X-Guize-Lab-Trace: {trace_id}\r\nAccept-Encoding: identity\r\nConnection: close\r\n")
    if authorization is not None:
        request += f"Authorization: {authorization}\r\n"
    end = tick() + 8_000_000_000
    wire = bytearray()
    with socket.create_connection(("127.0.0.1", port), timeout=8) as connection:
        connection.sendall((request + "\r\n").encode("ascii"))
        while tick() < end:
            connection.settimeout(max(0.01, (end - tick()) / 1_000_000_000))
            chunk = connection.recv(65536)
            if not chunk:
                return bytes(wire)
            wire.extend(chunk)
            if len(wire) > MAX_WIRE:
                raise ValueError("The fixture response exceeded its approved bound")
    raise TimeoutError("The fixture response did not finish")


def check_response(wire: bytes, parsed: tuple[int, dict, bytes], case: str, private: tuple[bytes, ...]) -> None:
    status, headers, body = parsed
    expected = {200: b"HTTP/1.1 200 OK\r\n", 401: b"HTTP/1.1 401 Unauthorized\r\n", 403: b"HTTP/1.1 403 Forbidden\r\n"}
    if status not in expected or not wire.startswith(expected[status]) or any(value in wire for value in private):
        raise ValueError("Unexpected response status line or private data")
    for key, value in headers.items():
        if key in ("date", "last-modified"):
            allowed = format_datetime(parsedate_to_datetime(value), usegmt=True) == value
        elif key == "content-disposition":
            allowed = value == "attachment; filename=\"listing-a.bin\"; filename*=utf-8''listing-a.bin"
        elif key == "etag":
            allowed = re.fullmatch(r'"[A-Za-z0-9._-]{1,128}"', value) is not None
        elif key == "content-length":
            allowed = value == str(len(body))
        else:
            allowed = value in FIXED_HEADER_VALUES.get(key, ())
        if not allowed:
            raise ValueError("Response includes fields outside the fixed fixture format")
    if case == "authenticated":
        if (status, len(body), sha256(body).hexdigest()) != (200, 32768, SAMPLE_DIGEST):
            raise ValueError("Authenticated response differs from the fixed synthetic asset")
    elif status not in (401, 403) or body not in (b"", b'{"error":"access_denied"}'):
        raise ValueError("The ordinary denial returned unexpected data")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--response", required=True, type=Path)
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.error("Run in the approved Linux fixture to share its native monotonic clock")
    start = tick()
    if args.request.exists() or args.response.exists() or args.request.resolve() == args.response.resolve():
        parser.error("Use distinct unused request and response paths")
    try:
        intent = json.loads(Path(os.environ["GUIZE_POC006_AUTH_INTENT_FILE"]).read_bytes())
        context = intent["context"]
        endpoint = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/dav/fixture/listing-a\.bin", context["endpointURL"])
        port = int(endpoint[1]) if endpoint else 0
        case = context["case"]
        reader_path = Path(os.environ["GUIZE_POC006_READER_FILE"]).resolve(strict=True)
        if reader_path.is_relative_to(REPOSITORY):
            raise ValueError("Reader configuration is inside the repository")
        service = json.loads(reader_path.with_name("service.json").read_bytes())
        reader = json.loads(reader_path.read_bytes())
        auth_ref = AUTH_REFS[case]
        trace_id = context["traceId"]
        if (not 1024 <= port <= 65535 or context["scope"] != SCOPE or service["scope"] != SCOPE
                or service["source"] != f"http://127.0.0.1:{port}/dav/fixture/"
                or service["manifestSha256"] != FIXTURE_MANIFEST
                or not re.fullmatch(r"[0-9a-f]{64}", intent["binarySha256"])
                or service["binarySha256"] != intent["binarySha256"]
                or reader["username"] != PRINCIPAL or context["principalId"] != PRINCIPAL
                or not re.fullmatch(r"guize_[A-Za-z0-9_-]{43}", reader["password"])
                or not re.fullmatch(r"[0-9a-f]{32}", trace_id)
                or not re.fullmatch(r"[0-9a-f]{32}", context["requestId"])):
            raise ValueError("Execution intent does not identify the approved local fixture")
        auth = None
        protected = [reader["password"].encode("ascii")]
        if auth_ref is not None:
            password = reader["password"] if case == "authenticated" else "poc006-local-dummy-invalid"
            encoded = b64encode(f"{PRINCIPAL}:{password}".encode("ascii"))
            protected.append(encoded)
            auth = "Basic " + encoded.decode("ascii")
        canonical = runpy.run_path(str(REPOSITORY / "specs/poc/check_program.py"))
        anchor = clock_anchor()
        requested = tick()
        request = {"schemaVersion": 1, "kind": "local_source_authentication_request", "context": context,
                   "httpMethod": "GET", "authMethod": "none" if auth_ref is None else "basic", "authRef": auth_ref,
                   "requestPrincipalId": PRINCIPAL if auth_ref is not None else None, "requestedAt": mapped_utc(anchor, requested)}
        with args.request.open("x", encoding="utf-8", newline="\n") as artifact:
            json.dump(request, artifact, indent=2, allow_nan=False)
            artifact.write("\n")
        wire = receive(port, trace_id, auth)
        finished = tick()
        check_response(wire, canonical["parse_local_source_http_response"](wire), case, tuple(protected))
        with args.response.open("xb") as artifact:
            artifact.write(wire)
    except (KeyError, OSError, RuntimeError, AttributeError, TypeError, ValueError):
        parser.error("The approved OpenList fixture response could not be retained")
    print(json.dumps({"processId": os.getpid(), "processStartNs": start, "requestStartNs": requested,
                      "responseFinishedNs": finished, "clockAnchor": anchor}))


if __name__ == "__main__":
    main()
