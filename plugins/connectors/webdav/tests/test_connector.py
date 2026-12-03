"""Exercise the packaged client against a synthetic DAV source."""

from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "package"))
from guize_webdav import OpenListSource, SourceError, WebDavConnector, transfer_version
from guize_webdav.capabilities import observed_capabilities
from guize_webdav.connector import FileVersion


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
        prefix = self.server.prefix
        if self.path != prefix:
            self.reply(404)
            return
        document = f"""<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:">
  <d:response><d:href>{prefix}</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>
  <d:response><d:href>{prefix}sample.bin</d:href><d:propstat><d:prop><d:resourcetype/><d:getcontentlength>16</d:getcontentlength><d:getetag>"fixture-v1"</d:getetag></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>
</d:multistatus>""".encode("utf-8")
        self.reply(207, document, Content_Type="application/xml")

    def do_HEAD(self):
        if self.path != self.server.prefix + "sample.bin":
            self.reply(404)
            return
        self.reply(200, self.server.payload, ETag=self.server.etag)

    def do_GET(self):
        if self.path != self.server.prefix + "sample.bin":
            self.reply(404)
            return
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
        self.server.prefix = "/dav/lab/"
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

    def test_unicode_and_space_in_configured_root_are_encoded_once(self):
        self.server.prefix = "/dav/%E5%AA%92%E4%BD%93/my%20folder/"
        configured = f"http://127.0.0.1:{self.server.server_port}/dav/媒体/my folder/"
        source = OpenListSource(configured)
        connector = WebDavConnector(source)
        self.assertEqual([entry.locator for entry in connector.list()], ["sample.bin"])
        version = connector.stat("sample.bin")
        self.assertEqual(connector.read_range(version, 0, 3), self.server.payload[:4])
        self.assertEqual(connector.read_full(version), self.server.payload)

    def test_healthy_fixture_completes_in_probe_budget(self):
        deadline = monotonic() + 0.65
        capabilities = observed_capabilities(self.connector, "sample.bin", self.server.payload, deadline=deadline)
        self.assertEqual(capabilities, ["LIST", "STAT", "RANGE_READ", "FULL_READ"])


class TestReadinessBudget(unittest.TestCase):
    def test_shared_budget_stops_later_capabilities(self):
        connector = Mock()
        times = iter((1.0, 1.1, 1.2, 1.3, 1.7, 1.7))
        connector.probe.return_value = {"reachable": True}
        connector.stat.return_value = FileVersion("sample.bin", 1, '"fixture-v1"')
        connector.read_range.return_value = b"x"
        deadline = 1.65
        with patch("guize_webdav.capabilities.monotonic", side_effect=lambda: next(times)):
            actual = observed_capabilities(connector, "sample.bin", b"x", deadline=deadline)
        self.assertEqual(actual, ["LIST", "STAT"])
        connector.probe.assert_called_once_with(deadline=deadline)
        connector.stat.assert_called_once_with("sample.bin", deadline=deadline)
        connector.read_range.assert_called_once_with(connector.stat.return_value, 0, 0, deadline=deadline)
        connector.read_full.assert_not_called()

    def test_deadline_cancels_waiting_connection_and_releases_handles(self):
        connection = Mock()
        watched_socket = connection.sock.dup.return_value
        stopped = Event()
        watched_socket.shutdown.side_effect = lambda _: stopped.set()

        def await_response():
            self.assertTrue(stopped.wait(1), "the deadline must interrupt the owned connection")
            raise OSError("read ended by deadline")

        connection.getresponse.side_effect = await_response
        source = OpenListSource("http://127.0.0.1:1/dav/lab/")
        with patch("guize_webdav.transport.http.client.HTTPConnection", return_value=connection):
            with self.assertRaisesRegex(SourceError, "DAV_DEADLINE_EXCEEDED"):
                source.observe("HEAD", "sample.bin", maximum_bytes=1, deadline=monotonic() + 0.05)
        watched_socket.shutdown.assert_called_once_with(socket.SHUT_RDWR)
        watched_socket.close.assert_called_once()
        connection.close.assert_called_once()
