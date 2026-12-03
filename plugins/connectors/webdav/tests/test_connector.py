"""Exercise the packaged client against a synthetic DAV source."""

from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "package"))
from guize_webdav import OpenListSource, SourceError, WebDavConnector, transfer_version


class Fixture(BaseHTTPRequestHandler):
    def reply(self, status, content=b"", **headers):
        self.send_response(status)
        self.send_header("Content-Length", str(len(content)))
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        if self.command != "HEAD" and content:
            self.wfile.write(content)

    def do_PROPFIND(self):
        document = b"""<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:">
  <d:response><d:href>/dav/lab/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>
  <d:response><d:href>/dav/lab/sample.bin</d:href><d:propstat><d:prop><d:resourcetype/><d:getcontentlength>16</d:getcontentlength><d:getetag>"fixture-v1"</d:getetag></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>
</d:multistatus>"""
        self.reply(207, document, Content_Type="application/xml")

    def do_HEAD(self):
        self.reply(200, self.server.payload, ETag=self.server.etag)

    def do_GET(self):
        tag, payload = self.server.etag, self.server.payload
        if self.headers.get("If-Match") not in (None, tag):
            self.reply(412, ETag=tag)
            return
        request = self.headers.get("Range")
        if request and self.headers.get("If-Range") == tag:
            first, last = map(int, request.removeprefix("bytes=").split("-", 1))
            media = payload[first:last + 1]
            self.reply(206, media, Content_Range=f"bytes {first}-{last}/{len(payload)}", ETag=tag)
        else:
            self.reply(200, payload, ETag=tag)

    def log_message(self, *_args):
        pass


class TestLocalWebDav(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        self.server.payload = b"0123456789abcdef"
        self.server.etag = '"fixture-v1"'
        self.thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05})
        self.thread.start()
        self.addCleanup(self.close_fixture)
        source = OpenListSource(f"http://127.0.0.1:{self.server.server_port}/dav/lab/")
        self.connector = WebDavConnector(source)

    def close_fixture(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def test_list_stat_range_and_complete_transfer(self):
        entries = self.connector.list()
        self.assertEqual([(entry.locator, entry.size_bytes) for entry in entries], [("sample.bin", 16)])
        self.assertIsNone(entries[0].stable_provider_id)
        version = self.connector.stat("sample.bin")
        self.assertEqual(self.connector.read_range(version, 4, 8), b"45678")
        with TemporaryDirectory(prefix="guize-webdav-object-") as workspace:
            target = Path(workspace) / "content"
            result = transfer_version(self.connector, version, target, chunk_bytes=4)
            self.assertEqual(target.read_bytes(), self.server.payload)
        self.assertEqual((result.size_bytes, result.sha256), (16, sha256(self.server.payload).hexdigest()))

    def test_version_change_leaves_preexisting_stage_untouched(self):
        version = self.connector.stat("sample.bin")
        self.server.etag = '"fixture-v2"'
        with TemporaryDirectory(prefix="guize-webdav-object-") as workspace:
            target = Path(workspace) / "content"
            target.write_bytes(b"previous-valid-stage")
            with self.assertRaisesRegex(SourceError, "DAV_RANGE_NO_LONGER_APPLICABLE"):
                transfer_version(self.connector, version, target, chunk_bytes=4)
            self.assertEqual(target.read_bytes(), b"previous-valid-stage")
            self.assertEqual(list(Path(workspace).iterdir()), [target])
