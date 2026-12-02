"""Regression checks for the evidence the OpenList collector may retain."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import capture_openlist_listing as collector
from capture_openlist_listing import check_reply, project_file_reply


MODIFIED = "2026-12-01T08:00:00+08:00"


class CaptureOpenListListingTest(unittest.TestCase):
    def setUp(self):
        self.item = {"name": "sample-a", "is_dir": True, "size": 0, "created": MODIFIED, "modified": MODIFIED,
                     "sign": "", "thumb": "", "type": 1, "hashinfo": "null", "hash_info": None}
        self.envelope = {"code": 200, "message": "success",
                         "data": {"content": [self.item], "total": 2, "readme": "", "header": "",
                                  "write": True, "write_content_bypass": False, "provider": "unknown"}}

    def reply(self, envelope, extra_headers=None):
        data = json.dumps(envelope).encode()
        headers = {"connection": "close", "content-length": str(len(data)),
                   "content-type": "application/json; charset=utf-8", "date": "Wed, 02 Dec 2026 00:00:00 GMT"}
        return 200, {**headers, **(extra_headers or {})}, data

    def test_native_directory_has_only_fixed_fields(self):
        check_reply(self.reply(self.envelope), page=1)
        with self.assertRaises(ValueError):
            check_reply(self.reply(self.envelope, {"set-cookie": "fixture-session"}), page=1)
        for key, value in (("sign", "fixture-signature"), ("thumb", "fixture-thumbnail"), ("extra", True)):
            with self.subTest(field=key):
                envelope = deepcopy(self.envelope)
                envelope["data"]["content"][0][key] = value
                with self.assertRaises(ValueError):
                    check_reply(self.reply(envelope), page=1)
        with self.assertRaises(ValueError):
            check_reply(self.reply(self.envelope), page=2)

    def test_file_projection_keeps_metadata_and_excludes_signature(self):
        fixture = {"id": "synthetic-file", "path": "listing-a.bin", "byteCount": 17,
                   "mtimeUtc": "2026-12-01T00:00:00+00:00", "sha256": "b" * 64, "immutableId": "sha256:" + "b" * 64}
        signature = "fixture-file-signature"
        self.item.update(name=fixture["path"], is_dir=False, size=17, sign=signature)
        reply = self.reply(self.envelope)
        native = reply[2]
        retained = project_file_reply(reply, native, fixture, page=1)
        self.assertNotIn(signature.encode(), retained)
        observed = json.loads(retained)
        self.assertTrue(observed["signaturePresent"])
        self.assertEqual(observed["modifiedAt"], MODIFIED)
        self.assertEqual(observed["fixtureVersion"], fixture["immutableId"])
        self.assertEqual(observed["nativeResponseSha256"], sha256(native).hexdigest())
        self.item["size"] += 1
        with self.assertRaises(ValueError):
            project_file_reply(self.reply(self.envelope), native, fixture, page=1)

    def test_alternate_build_must_match_the_explicitly_approved_digest(self):
        with TemporaryDirectory(prefix="poc006-listing-build-") as folder:
            root = Path(folder)
            reader, request, response, stderr = (root / name for name in ("reader.json", "request.json", "response.http", "stderr.txt"))
            selected_build = "a" * 64
            reader.write_text(json.dumps({"username": "poc006-source-reader", "password": "guize_" + "x" * 43}), encoding="utf-8")
            (root / "service.json").write_text(json.dumps({
                "scope": collector.SCOPE, "source": "http://127.0.0.1:15626/dav/fixture/",
                "manifestSha256": collector.FIXTURE_MANIFEST, "directoryListingPath": collector.DIRECTORY_LISTING_PATH,
                "binarySha256": selected_build,
            }), encoding="utf-8")
            request.write_text(json.dumps({
                "scope": collector.SCOPE, "kind": "local_source_listing_request", "httpMethod": "POST",
                "endpointURL": "http://127.0.0.1:15626/api/fs/list",
                "body": {"path": collector.DIRECTORY_LISTING_PATH, "page": 1, "per_page": 1, "refresh": False},
            }), encoding="utf-8")
            _, headers, body = self.reply(self.envelope)
            wire = b"HTTP/1.1 200 OK\r\n" + "".join(f"{key}: {value}\r\n" for key, value in headers.items()).encode() + b"\r\n" + body
            argv = ["capture_openlist_listing.py", "--request", str(request), "--response", str(response), "--stderr", str(stderr)]
            with patch.dict(os.environ, {"GUIZE_POC006_READER_FILE": str(reader)}), \
                 patch.object(collector, "api", return_value={"token": "synthetic-test-session"}) as login, \
                 patch.object(collector, "request_page", return_value=wire):
                with patch.object(sys, "argv", argv), patch.object(sys, "stderr"):
                    with self.assertRaises(SystemExit):
                        collector.main()
                login.assert_not_called()
                with patch.object(sys, "argv", [*argv, "--openlist-sha256", selected_build]):
                    collector.main()
            self.assertEqual(response.read_bytes(), wire)
            self.assertEqual(stderr.read_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
