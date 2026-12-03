"""Guize SourceConnector operation prototype using the fixed read-only DAV transport."""

from dataclasses import dataclass
import re

from .transport import MAX_BODY_BYTES, OpenListSource, SourceError


STRONG_ETAG = re.compile(r'"[^"\x00-\x20\x7f]*"')
CONTENT_RANGE = re.compile(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)")
HEALTH_DIRECTORY_BYTES = 64 * 1024


@dataclass(frozen=True)
class ListedObject:
    locator: str
    directory: bool
    size_bytes: int | None
    etag: str | None
    stable_provider_id: str | None = None


@dataclass(frozen=True)
class FileVersion:
    locator: str
    size_bytes: int
    etag: str | None


class WebDavConnector:
    def __init__(self, source: OpenListSource, *, directory_limit: int = MAX_BODY_BYTES):
        if type(directory_limit) is not int or not 0 < directory_limit <= MAX_BODY_BYTES:
            raise ValueError("Invalid WebDAV directory limit")
        self.source = source
        self.directory_limit = directory_limit

    def probe(self, *, deadline=None):
        limit = self.directory_limit if deadline is None else min(self.directory_limit, HEALTH_DIRECTORY_BYTES)
        self.source.directory_entries(
            self.source.observe("PROPFIND", maximum_bytes=limit, deadline=deadline)
        )
        return {"reachable": True, "listing": "DAV_DEPTH_1", "nativePagination": False,
                "stableProviderIdentity": False}

    def list(self, directory=""):
        observation = self.source.observe("PROPFIND", directory, maximum_bytes=self.directory_limit)
        result = self.source.directory_entries(observation)
        return tuple(
            ListedObject(row["locator"], row["isDirectory"], row["sizeBytes"], row["etag"])
            for row in result["entries"]
            if row["locator"] != observation["locator"]
        )

    def stat(self, locator, *, deadline=None):
        observation = self.source.observe("HEAD", locator, maximum_bytes=1, deadline=deadline)
        if observation["status"] != 200 or not observation["bodyComplete"]:
            raise SourceError("DAV_STAT_UNAVAILABLE")
        headers = observation["headers"]
        length = headers.get("content-length")
        if length is None or not re.fullmatch(r"[0-9]{1,19}", length) or int(length) >= 2**63:
            raise SourceError("DAV_STAT_SIZE_REQUIRED")
        return FileVersion(observation["locator"], int(length), headers.get("etag"))

    def read_range(self, version: FileVersion, start: int, end: int, *, deadline=None):
        if (type(start) is not int or type(end) is not int
                or not 0 <= start <= end < version.size_bytes or end - start + 1 > MAX_BODY_BYTES):
            raise SourceError("DAV_RANGE_OUT_OF_BOUNDS")
        if version.etag is None or STRONG_ETAG.fullmatch(version.etag) is None:
            raise SourceError("DAV_STRONG_ETAG_REQUIRED")
        limit = end - start + 1
        try:
            observation = self.source.observe(
                "GET", version.locator, maximum_bytes=limit, deadline=deadline,
                headers={"Range": f"bytes={start}-{end}", "If-Range": version.etag},
            )
        except SourceError as error:
            if (error.code == "RESPONSE_BODY_LIMIT" and error.observation
                    and error.observation["status"] == 200):
                raise SourceError("DAV_RANGE_NO_LONGER_APPLICABLE") from None
            raise
        if observation["status"] == 200:
            raise SourceError("DAV_RANGE_NO_LONGER_APPLICABLE")
        headers = observation["headers"]
        metadata = CONTENT_RANGE.fullmatch(headers.get("content-range", ""))
        if (observation["status"] != 206 or not observation["bodyComplete"]
                or headers.get("etag") != version.etag or metadata is None
                or tuple(map(int, metadata.groups())) != (start, end, version.size_bytes)
                or len(observation["body"]) != limit):
            raise SourceError("DAV_RANGE_RESPONSE_INCONSISTENT")
        return observation["body"]

    def read_full(self, version: FileVersion, *, deadline=None):
        if not 0 <= version.size_bytes <= MAX_BODY_BYTES:
            raise SourceError("DAV_FULL_READ_LIMIT")
        if version.etag is None or STRONG_ETAG.fullmatch(version.etag) is None:
            raise SourceError("DAV_STRONG_ETAG_REQUIRED")
        observation = self.source.observe(
            "GET", version.locator, maximum_bytes=max(1, version.size_bytes), deadline=deadline,
            headers={"If-Match": version.etag},
        )
        if (observation["status"] != 200 or not observation["bodyComplete"]
                or observation["headers"].get("etag") != version.etag
                or len(observation["body"]) != version.size_bytes):
            raise SourceError("DAV_FULL_RESPONSE_INCONSISTENT")
        return observation["body"]
