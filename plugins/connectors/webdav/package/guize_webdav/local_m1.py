"""Bounded stdin/stdout operations for the loopback M1 control service."""
from dataclasses import asdict
from hashlib import sha256
import json
import os
import sys
import time

from .connector import FileVersion, STRONG_ETAG, WebDavConnector
from .transport import OpenListSource, SourceError


MAX_RANGE = 1024 * 1024
HEADER_BYTES = 128 * 1024
MAX_HANDOFF_BYTES = 16 * 1024 * 1024


def boxes(data):
    offset = 0
    while offset + 8 <= len(data):
        size = int.from_bytes(data[offset:offset + 4], "big")
        if size < 8 or offset + size > len(data):
            return
        yield data[offset + 4:offset + 8], data[offset + 8:offset + size]
        offset += size


def children(data, kind):
    return [payload for tag, payload in boxes(data) if tag == kind]


def h264_mp4(header):
    """Identify the narrow M1 rendition: one AVC video track and no other tracks."""
    if not children(header, b"ftyp"):
        return False
    movies = children(header, b"moov")
    if len(movies) != 1:
        return False
    tracks = children(movies[0], b"trak")
    if len(tracks) != 1:
        return False
    media = children(tracks[0], b"mdia")
    if len(media) != 1:
        return False
    handlers = children(media[0], b"hdlr")
    if len(handlers) != 1 or handlers[0][8:12] != b"vide":
        return False
    info = children(media[0], b"minf")
    tables = children(info[0], b"stbl") if len(info) == 1 else []
    descriptions = children(tables[0], b"stsd") if len(tables) == 1 else []
    if len(descriptions) != 1 or descriptions[0][:8] != b"\x00\x00\x00\x00\x00\x00\x00\x01":
        return False
    entries = list(boxes(descriptions[0][8:]))
    return len(entries) == 1 and entries[0][0] in (b"avc1", b"avc3") and bool(children(entries[0][1][78:], b"avcC"))


def discover(connector, root):
    objects = connector.list(root)
    if len(objects) != 1 or objects[0].directory:
        raise SourceError("M1_SINGLE_FILE_ROOT_REQUIRED")
    listed = objects[0]
    version = connector.stat(listed.locator)
    if (not 8 <= version.size_bytes or version.etag is None or not STRONG_ETAG.fullmatch(version.etag)
            or listed.etag not in (None, version.etag) or listed.size_bytes not in (None, version.size_bytes)):
        raise SourceError("M1_VERSION_METADATA_INCONSISTENT")
    header = connector.read_range(version, 0, min(version.size_bytes, HEADER_BYTES) - 1,
                                  deadline=time.monotonic() + 4)
    if not h264_mp4(header):
        raise SourceError("M1_AVC_RENDITION_REQUIRED")
    return {**asdict(version), "header_sha256": sha256(header).hexdigest()}


def content_sha256(connector, version, header_sha256):
    if not 8 <= version.size_bytes <= MAX_HANDOFF_BYTES:
        raise SourceError("M1_HANDOFF_SIZE_LIMIT")
    deadline = time.monotonic() + 8
    digest = sha256()
    for start in range(0, version.size_bytes, MAX_RANGE):
        end = min(version.size_bytes, start + MAX_RANGE) - 1
        data = connector.read_range(version, start, end, deadline=deadline)
        if start == 0 and sha256(data[:HEADER_BYTES]).hexdigest() != header_sha256:
            raise SourceError("M1_VERSION_METADATA_INCONSISTENT")
        digest.update(data)
    return digest.hexdigest().encode("ascii")


def run(settings, request):
    connector = WebDavConnector(OpenListSource(
        settings["GUIZE_M1_DAV_ENDPOINT"], timeout=3,
        username=settings.get("GUIZE_WEBDAV_BASIC_USER"), password=settings.get("GUIZE_WEBDAV_BASIC_PASSWORD"),
    ), directory_limit=64 * 1024)
    if request == {"op": "discover"}:
        return json.dumps(discover(connector, settings["GUIZE_M1_DAV_ROOT"])).encode()
    if request["locator"].rpartition("/")[0] != settings["GUIZE_M1_DAV_ROOT"]:
        raise SourceError("M1_LOCATOR_OUTSIDE_ROOT")
    version = FileVersion(request["locator"], request["size"], request["etag"])
    if request["op"] == "sha256" and set(request) == {"op", "locator", "size", "etag", "header_sha256"}:
        return content_sha256(connector, version, request["header_sha256"])
    if request["op"] == "range" and set(request) == {"op", "locator", "size", "etag", "start", "end"}:
        if request["end"] - request["start"] + 1 > MAX_RANGE:
            raise SourceError("M1_RANGE_LIMIT")
        return connector.read_range(version, request["start"], request["end"], deadline=time.monotonic() + 4)
    raise SourceError("M1_UNKNOWN_OPERATION")


def main():
    try:
        payload = sys.stdin.buffer.read(65537)
        if len(payload) > 65536:
            return 2
        sys.stdout.buffer.write(run(os.environ, json.loads(payload)))
        return 0
    except (KeyError, OSError, TypeError, ValueError):
        # The Java caller classifies the failure without source URLs or credentials.
        return 2


if __name__ == "__main__":
    sys.exit(main())
