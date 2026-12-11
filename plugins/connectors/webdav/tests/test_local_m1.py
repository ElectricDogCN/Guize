from hashlib import sha256
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "plugins/connectors/webdav/package"))
from guize_webdav.connector import FileVersion, WebDavConnector
from guize_webdav.local_m1 import HEADER_BYTES, MAX_HANDOFF_BYTES, MAX_RANGE, content_sha256, h264_mp4
from guize_webdav.transport import SourceError


class LocalRenditionTest(unittest.TestCase):
    def test_synthetic_clip_has_the_expected_codec_and_plain_text_does_not(self):
        sample = (ROOT / "tests/e2e/m1/sample.mp4").read_bytes()
        self.assertTrue(h264_mp4(sample))
        self.assertFalse(h264_mp4(sample[:32]))
        self.assertFalse(h264_mp4(b"not an mp4"))


class FullHandoffDigestTest(unittest.TestCase):
    def test_digest_covers_all_ranges_with_a_shared_deadline(self):
        first, last = b"a" * MAX_RANGE, b"last chunk"
        version = FileVersion("media/sample.mp4", len(first) + len(last), '"version"')
        connector = Mock(spec=WebDavConnector)
        connector.read_range.side_effect = [first, last]

        observed = content_sha256(connector, version, sha256(first[:HEADER_BYTES]).hexdigest())
        self.assertEqual(observed.decode("ascii"), sha256(first + last).hexdigest())
        first_call, last_call = connector.read_range.call_args_list
        self.assertEqual(first_call.args, (version, 0, MAX_RANGE - 1))
        self.assertEqual(last_call.args, (version, MAX_RANGE, version.size_bytes - 1))
        self.assertEqual(first_call.kwargs["deadline"], last_call.kwargs["deadline"])

    def test_digest_rejects_a_changed_header_or_an_object_above_the_limit(self):
        connector = Mock(spec=WebDavConnector)
        connector.read_range.return_value = b"a" * MAX_RANGE
        stale = FileVersion("media/sample.mp4", MAX_RANGE + 1, '"version"')
        with self.assertRaisesRegex(SourceError, "M1_VERSION_METADATA_INCONSISTENT"):
            content_sha256(connector, stale, sha256(b"different header").hexdigest())
        connector.read_range.assert_called_once()
        connector.reset_mock()

        oversized = FileVersion(stale.locator, MAX_HANDOFF_BYTES + 1, stale.etag)
        with self.assertRaisesRegex(SourceError, "M1_HANDOFF_SIZE_LIMIT"):
            content_sha256(connector, oversized, sha256(b"a" * HEADER_BYTES).hexdigest())
        connector.read_range.assert_not_called()
