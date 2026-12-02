"""Record one page from the fixed OpenList synthetic fixtures."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import socket
from time import monotonic

from provision_openlist import DIRECTORY_LISTING_PATH, DIRECTORY_NAMES, api, load_samples


REPOSITORY = Path(__file__).resolve().parents[2]
SCOPE = "GENERIC_OPENLIST_SANDBOX"
OPENLIST_BUILD = "64d4f1af1097b8bccf9d6d43f9d05a1b83df50d49e4ccf3d8151a5bea7d53742"
FIXTURE_MANIFEST = "788d63d4e97b77dcbebcd2e1ecf96af6d0ffc80430ac011064e61799cad3b83b"
MAX_RESPONSE = 327680
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?(?:Z|[+-][0-9]{2}:[0-9]{2})")


def request_page(port: int, token: str, payload: dict) -> bytes:
    body = json.dumps(payload, separators=(",", ":")).encode("ascii")
    headers = (
        "POST /api/fs/list HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{port}\r\n"
        "Connection: close\r\n"
        "Accept-Encoding: identity\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Authorization: {token}\r\n\r\n"
    ).encode("ascii")
    wire = bytearray()
    deadline = monotonic() + 8
    with socket.create_connection(("127.0.0.1", port), timeout=8) as connection:
        connection.sendall(headers + body)
        while monotonic() < deadline:
            connection.settimeout(max(0.01, deadline - monotonic()))
            chunk = connection.recv(65536)
            if not chunk:
                return bytes(wire)
            wire.extend(chunk)
            if len(wire) > MAX_RESPONSE:
                raise ValueError("OpenList directory reply exceeded its approved limit")
    raise TimeoutError("OpenList directory reply did not finish in the bounded interval")


def unique_fields(pairs: list) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated JSON field in the directory reply")
    return result


def check_reply(reply: tuple[int, dict, bytes], page: int) -> None:
    status, headers, body = reply
    if (
        status != 200
        or set(headers) != {"connection", "content-length", "content-type", "date"}
        or headers["connection"].lower() != "close"
        or headers["content-length"] != str(len(body))
        or headers["content-type"].lower() != "application/json; charset=utf-8"
        or format_datetime(parsedate_to_datetime(headers["date"]), usegmt=True) != headers["date"]
    ):
        raise ValueError("Unexpected native headers in the synthetic directory reply")
    result = json.loads(body, object_pairs_hook=unique_fields)
    if set(result) != {"code", "data", "message"} or result["code"] != 200 or result["message"] != "success":
        raise ValueError("Unexpected API envelope in the synthetic directory reply")
    data = result["data"]
    listing = data["content"]
    expected_data = {"content": listing, "total": 2, "readme": "", "header": "", "write": data["write"],
                     "write_content_bypass": False, "provider": "unknown"}
    if data != expected_data or type(data["write"]) is not bool or len(listing) != 1:
        raise ValueError("Unexpected pagination or annotations in the synthetic directory reply")
    item, = listing
    timestamps = {key: item[key] for key in ("modified", "created")}
    expected = {
        "name": DIRECTORY_NAMES[page - 1], "size": 0, "is_dir": True, "sign": "", "thumb": "",
        "type": 1, "hashinfo": "null", "hash_info": None, **timestamps,
    }
    if item != expected or any(not TIMESTAMP.fullmatch(value) for value in timestamps.values()):
        raise ValueError("Unexpected content in the synthetic directory reply")


def project_file_reply(reply: tuple[int, dict, bytes], wire: bytes, sample: dict, page: int) -> bytes:
    status, _, body = reply
    result = json.loads(body, object_pairs_hook=unique_fields)
    data = result["data"]
    item, = data["content"]
    modified = datetime.fromisoformat(item["modified"])
    if (
        (status, result["code"], data["total"]) != (200, 200, 2)
        or (item["name"], item["size"]) != (sample["path"], sample["byteCount"])
        or item["is_dir"] is not False or item["hashinfo"] != "null"
        or modified != datetime.fromisoformat(sample["mtimeUtc"])
        or not isinstance(item["sign"], str) or not item["sign"]
    ):
        raise ValueError("Unexpected metadata for the approved synthetic file")
    return (json.dumps({
        "scope": SCOPE,
        "page": page,
        "total": data["total"],
        "status": status,
        "name": item["name"],
        "byteCount": item["size"],
        "modifiedAt": modified.isoformat(),
        "fixtureId": sample["id"],
        "fixtureVersion": sample["immutableId"],
        "fixtureSha256": sample["sha256"],
        "signaturePresent": True,
        "nativeResponseSha256": sha256(wire).hexdigest(),
        "nativeResponseBytes": len(wire),
        "observedAt": datetime.now(timezone.utc).isoformat(),
    }, indent=2) + "\n").encode()


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--response", required=True, type=Path)
    parser.add_argument("--stderr", required=True, type=Path)
    parser.add_argument("--file-metadata", action="store_true")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--openlist-sha256", default=OPENLIST_BUILD, help="Exact approved Linux executable digest")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{64}", args.openlist_sha256):
        parser.error("Use a lower-case SHA-256 digest for the approved OpenList executable")
    if args.file_metadata != (args.manifest is not None):
        parser.error("Use --file-metadata and --manifest together for the supplemental file coverage")
    if args.response.resolve() == args.stderr.resolve() or args.response.exists() or args.stderr.exists():
        parser.error("Use distinct unused output paths")

    try:
        reader_path = Path(os.environ["GUIZE_POC006_READER_FILE"]).resolve(strict=True)
        if reader_path.is_relative_to(REPOSITORY):
            raise ValueError("Reader configuration must be outside this repository")
        reader = json.loads(reader_path.read_bytes())
        service = json.loads(reader_path.with_name("service.json").read_bytes())
        request = json.loads(args.request.read_bytes())
        matched = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/api/fs/list", request["endpointURL"])
        port = int(matched[1]) if matched else 0
        body = request["body"]
        page = body["page"]
        path = "/fixture" if args.file_metadata else DIRECTORY_LISTING_PATH
        if (
            not 1024 <= port <= 65535
            or request["kind"] != "local_source_listing_request"
            or request["scope"] != service["scope"] or service["scope"] != SCOPE
            or request["httpMethod"] != "POST"
            or service["source"] != f"http://127.0.0.1:{port}/dav/fixture/"
            or service["directoryListingPath"] != DIRECTORY_LISTING_PATH
            or service["binarySha256"] != args.openlist_sha256
            or service["manifestSha256"] != FIXTURE_MANIFEST
            or reader["username"] != "poc006-source-reader"
            or not re.fullmatch(r"guize_[A-Za-z0-9_-]{43}", reader["password"])
            or type(page) is not int or page not in (1, 2)
            or type(body["per_page"]) is not int
            or body != {"path": path, "page": page, "per_page": 1, "refresh": False}
            or body["refresh"] is not False
        ):
            raise ValueError("Request and service do not identify the same directory fixture")
        if args.file_metadata:
            samples = load_samples(args.manifest.resolve(strict=True), FIXTURE_MANIFEST)
            sample = samples[page - 1][1]
        token = api(port, "/api/auth/login", reader)["token"]
        if not re.fullmatch(r"[A-Za-z0-9._~-]{1,4096}", token):
            raise ValueError("Unexpected fixture login response")
        wire = request_page(port, token, body)
        if (not wire.startswith(b"HTTP/1.1 200 OK\r\n") or token.encode("ascii") in wire
                or reader["password"].encode("ascii") in wire):
            raise ValueError("Unexpected status line or private fixture data in the response")
        canonical = runpy.run_path(str(REPOSITORY / "specs/poc/check_program.py"))
        reply = canonical["parse_local_source_http_response"](wire)
        if args.file_metadata:
            retained = project_file_reply(reply, wire, sample, page)
        else:
            check_reply(reply, page)
            retained = wire
    except (KeyError, OSError, RuntimeError, TypeError, ValueError, AttributeError):
        parser.error("OpenList synthetic directory response could not be safely retained")

    with args.response.open("xb") as output:
        output.write(retained)
    args.stderr.touch(exist_ok=False)


if __name__ == "__main__":
    main()
