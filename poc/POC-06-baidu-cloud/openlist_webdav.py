"""Read-only WebDAV transport for the isolated POC-006 OpenList instance."""

from base64 import b64encode
from dataclasses import dataclass
from http.client import HTTPConnection, IncompleteRead
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree


DAV = "{DAV:}"
MAX_RESPONSE_BYTES = 256 * 1024
LIST_QUERY = b"""<?xml version="1.0" encoding="utf-8"?>
<propfind xmlns="DAV:">
  <prop><resourcetype/><getcontentlength/><getetag/></prop>
</propfind>"""


@dataclass(frozen=True)
class SourceFile:
    name: str
    size: int
    etag: str | None


@dataclass(frozen=True)
class SourceResponse:
    status: int
    body: bytes
    etag: str | None
    retry_after: str | None


class SourceStatusError(Exception):
    def __init__(self, response: SourceResponse):
        super().__init__(f"OpenList returned HTTP {response.status}")
        self.response = response


def parse_listing(document: bytes, endpoint: str) -> tuple[SourceFile, ...]:
    if b"<!DOCTYPE" in document.upper():
        raise ValueError("An OpenList listing must not declare a document type")
    root = ElementTree.fromstring(document)
    if root.tag != f"{DAV}multistatus":
        raise ValueError("Expected a WebDAV multistatus document")
    location = urlsplit(endpoint)
    parent = unquote(location.path)
    files = {}
    observed_names = set()
    for entry in root.findall(f"{DAV}response"):
        href = urlsplit(entry.findtext(f"{DAV}href") or "")
        if href.query or href.fragment or (href.netloc and href.netloc != location.netloc):
            raise ValueError("Listing references a different OpenList origin")
        if href.scheme and href.scheme != location.scheme:
            raise ValueError("Listing references a different OpenList scheme")
        path = unquote(href.path)
        if path.rstrip("/") == parent.rstrip("/"):
            continue
        if not path.startswith(parent):
            raise ValueError("Listing references a file outside the fixture root")
        name = path[len(parent):].rstrip("/")
        if not name or "/" in name or "\\" in name or name in {".", ".."} or name in observed_names:
            raise ValueError("Expected unique direct children of the OpenList fixture root")
        observed_names.add(name)
        properties = []
        for result in entry.findall(f"{DAV}propstat"):
            status = (result.findtext(f"{DAV}status") or "").split()
            prop = result.find(f"{DAV}prop")
            if len(status) >= 2 and status[1] == "200" and prop is not None:
                properties.append(prop)
        if len(properties) != 1:
            raise ValueError("Expected one successful property set per OpenList item")
        prop = properties[0]
        resource_type = prop.find(f"{DAV}resourcetype")
        if resource_type is None:
            raise ValueError("WebDAV did not identify the resource type")
        if resource_type.find(f"{DAV}collection") is not None:
            continue
        size = int(prop.findtext(f"{DAV}getcontentlength") or "-1")
        if size < 0:
            raise ValueError("WebDAV did not provide a valid file length")
        files[name] = SourceFile(name, size, prop.findtext(f"{DAV}getetag"))
    return tuple(files[name] for name in sorted(files))


class OpenListWebdav:
    def __init__(self, endpoint: str, username: str, password: str):
        url = urlsplit(endpoint)
        root = unquote(url.path)
        if (url.scheme != "http" or url.hostname != "127.0.0.1" or not url.port
                or url.username is not None or url.password is not None or url.query or url.fragment
                or not root.startswith("/dav/") or not root.endswith("/")
                or any(part in {".", ".."} for part in root.split("/")) or "\\" in root):
            raise ValueError("Use the approved loopback WebDAV fixture endpoint")
        if not username or ":" in username or not password:
            raise ValueError("Expected credentials for the local read-only principal")
        self.endpoint = endpoint
        self.host, self.port, self.root = url.hostname, url.port, url.path
        value = b64encode(f"{username}:{password}".encode()).decode("ascii")
        self._authorization = f"Basic {value}"

    def list_files(self) -> tuple[SourceFile, ...]:
        response = self._request("PROPFIND", self.root, LIST_QUERY, {
            "Depth": "1", "Content-Type": "application/xml; charset=utf-8",
        })
        if response.status != 207:
            raise SourceStatusError(response)
        return parse_listing(response.body, self.endpoint)

    def read_file(self, name: str) -> SourceResponse:
        if not name or "/" in name or "\\" in name or name in {".", ".."}:
            raise ValueError("Expected a file name from the approved fixture root")
        response = self._request("GET", self.root + quote(name, safe=""))
        if response.status != 200:
            raise SourceStatusError(response)
        return response

    def _request(self, method: str, path: str, body: bytes | None = None,
                 request_headers: dict[str, str] | None = None) -> SourceResponse:
        headers = {**(request_headers or {}), "Authorization": self._authorization}
        connection = HTTPConnection(self.host, self.port, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers)
            with connection.getresponse() as response:
                expected_status = 207 if method == "PROPFIND" else 200
                expected_bytes = response.length if response.status == expected_status else None
                if expected_bytes is not None and expected_bytes > MAX_RESPONSE_BYTES:
                    raise ValueError("OpenList response exceeds the local fixture limit")
                data = response.read(MAX_RESPONSE_BYTES + 1)
                if len(data) > MAX_RESPONSE_BYTES:
                    raise ValueError("OpenList response exceeds the local fixture limit")
                if expected_bytes is not None and len(data) < expected_bytes:
                    raise IncompleteRead(data, expected_bytes - len(data))
                return SourceResponse(response.status, data, response.getheader("ETag"),
                                      response.getheader("Retry-After"))
        finally:
            connection.close()
