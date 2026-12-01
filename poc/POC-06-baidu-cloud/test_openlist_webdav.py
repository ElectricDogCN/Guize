"""Offline checks for the fixed OpenList input and bounded WebDAV reads."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch

from openlist_webdav import MAX_RESPONSE_BYTES, OpenListWebdav
from provision_openlist import load_samples
from run_local_sync import read_fixture_request
from source_retry import retry_source


MANIFEST = Path(__file__).resolve().parents[2] / "evidence/POC-006/local-trial-v1/fixture-manifest.json"
APPROVED_MANIFEST_SHA256 = "788d63d4e97b77dcbebcd2e1ecf96af6d0ffc80430ac011064e61799cad3b83b"


def reply(data, expected, *, status=200, retry_after=None):
    response = MagicMock()
    response.length = expected
    response.status = status
    response.read.return_value = data
    response.getheader.side_effect = {"Retry-After": retry_after}.get
    response.__enter__.return_value = response
    return response


class TestWebDavRead(TestCase):
    def setUp(self):
        self.client = OpenListWebdav("http://127.0.0.1:15626/dav/fixture/", "fixture", "fixture")

    @patch("openlist_webdav.HTTPConnection")
    def test_truncated_body_uses_bounded_retry(self, connection):
        payload = b"fixture bytes"
        partial = reply(payload[:3], len(payload))
        complete = reply(payload, len(payload))
        connection.return_value.getresponse.side_effect = [partial, complete]
        result = retry_source(lambda: self.client.read_file("listing-a.bin"), max_attempts=2, max_backoff=0)

        self.assertEqual([attempt.classification for attempt in result.attempts], ["network_disconnect", "success"])
        self.assertEqual(result.value.body, payload)
        for response in (partial, complete):
            response.read.assert_called_once_with(MAX_RESPONSE_BYTES + 1)

    @patch("openlist_webdav.HTTPConnection")
    def test_short_denial_remains_a_single_permanent_failure(self, connection):
        denied = reply(b"denied", 32, status=403)
        connection.return_value.getresponse.return_value = denied
        result = retry_source(lambda: self.client.read_file("listing-a.bin"), max_attempts=3, max_backoff=2)

        self.assertEqual([(attempt.classification, attempt.status) for attempt in result.attempts],
                         [("http_failure", 403)])
        self.assertFalse(result.succeeded)

    @patch("source_retry.sleep")
    @patch("openlist_webdav.HTTPConnection")
    def test_short_rate_limit_uses_retry_after(self, connection, wait):
        limited = reply(b"later", 32, status=429, retry_after="1")
        complete = reply(b"fixture bytes", len(b"fixture bytes"))
        connection.return_value.getresponse.side_effect = [limited, complete]
        result = retry_source(lambda: self.client.read_file("listing-a.bin"), max_attempts=2, max_backoff=2)

        self.assertEqual([(attempt.classification, attempt.status) for attempt in result.attempts],
                         [("http_429", 429), ("success", None)])
        wait.assert_called_once_with(1.0)
        self.assertEqual(result.value.body, b"fixture bytes")

    @patch("openlist_webdav.HTTPConnection")
    def test_oversize_declared_body_is_rejected_before_reading(self, connection):
        response = reply(b"", MAX_RESPONSE_BYTES + 1)
        connection.return_value.getresponse.return_value = response

        with self.assertRaisesRegex(ValueError, "local fixture limit"):
            self.client.read_file("listing-a.bin")

        response.read.assert_not_called()

    @patch("openlist_webdav.HTTPConnection")
    def test_unknown_length_keeps_the_read_bound(self, connection):
        complete = reply(b"fixture bytes", None)
        oversized = reply(b"x" * (MAX_RESPONSE_BYTES + 1), None)
        connection.return_value.getresponse.side_effect = [complete, oversized]

        self.assertEqual(self.client.read_file("listing-a.bin").body, b"fixture bytes")
        with self.assertRaisesRegex(ValueError, "local fixture limit"):
            self.client.read_file("listing-a.bin")

        for response in (complete, oversized):
            response.read.assert_called_once_with(MAX_RESPONSE_BYTES + 1)


class TestFixedFixture(TestCase):
    def test_original_manifest_and_recipe_recreate_the_approved_input(self):
        raw = MANIFEST.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), APPROVED_MANIFEST_SHA256)
        with TemporaryDirectory() as directory:
            path = Path(directory)
            manifest = path / "fixture-manifest.json"
            manifest.write_bytes(raw)
            fixtures = path / "fixture-source"
            fixtures.mkdir()
            for row in json.loads(raw)["fixtures"]:
                name, size = row["path"], row["byteCount"]
                seed = f"guize:poc006:local-fixture:v1:{name}".encode()
                blocks = (sha256(seed + index.to_bytes(4, "big")).digest() for index in range((size + 31) // 32))
                (fixtures / name).write_bytes(b"".join(blocks)[:size])

            samples = load_samples(manifest, APPROVED_MANIFEST_SHA256)
            sample, listing = read_fixture_request(manifest, APPROVED_MANIFEST_SHA256, "poc006-local-sample-a")

        self.assertEqual(sample, samples[0][1])
        self.assertEqual(listing, {"listing-a.bin": 32768, "listing-b.bin": 16384})
