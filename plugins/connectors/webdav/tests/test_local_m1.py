import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "plugins/connectors/webdav/package"))
from guize_webdav.local_m1 import h264_mp4


class LocalRenditionTest(unittest.TestCase):
    def test_synthetic_clip_has_the_expected_codec_and_plain_text_does_not(self):
        sample = (ROOT / "tests/e2e/m1/sample.mp4").read_bytes()
        self.assertTrue(h264_mp4(sample))
        self.assertFalse(h264_mp4(sample[:32]))
        self.assertFalse(h264_mp4(b"not an mp4"))
