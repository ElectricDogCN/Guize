"""Test the isolated fixture's one-use rotation callback without authentication I/O."""

import json
from unittest import TestCase
from unittest.mock import Mock, patch

from provision_openlist import new_reader_rotation


class ReaderCredentialRotationTest(TestCase):
    def setUp(self):
        self.identity = {"id": 7, "username": "poc006-source-reader", "base_path": "/poc006",
                         "role": 0, "permission": 256, "disabled": False}
        self.server = Mock()
        self.server.poll.return_value = None

    def test_rotation_preserves_role_and_returns_no_credential(self):
        with patch("provision_openlist.api", side_effect=[self.identity, None, self.identity]) as api, \
             patch("provision_openlist.secrets.token_urlsafe", return_value="fixture-placeholder"):
            rotate = new_reader_rotation(15626, "opaque-fixture-token", self.identity, self.server)
            receipt = rotate()
            with self.assertRaisesRegex(RuntimeError, "may run once"):
                rotate()

        self.assertEqual(api.call_count, 3)
        args, kwargs = api.call_args_list[1]
        self.assertEqual(args[:2], (15626, "/api/admin/user/update"))
        self.assertEqual(args[2], {**self.identity, "password": "guize_fixture-placeholder"})
        self.assertEqual(kwargs, {"token": "opaque-fixture-token"})
        self.assertTrue(receipt["readerPermissionsPreserved"])
        self.assertEqual(receipt["previousCredentialRef"], "secretref_poc006_reader")
        self.assertNotIn("fixture-placeholder", json.dumps(receipt))
        self.assertNotIn("opaque-fixture-token", json.dumps(receipt))

    def test_unexpected_original_privilege_prevents_any_change(self):
        with patch("provision_openlist.api", return_value={**self.identity, "permission": 0}) as api:
            rotate = new_reader_rotation(15626, "opaque-fixture-token", self.identity, self.server)
            with self.assertRaisesRegex(RuntimeError, "identity changed"):
                rotate()
            with self.assertRaisesRegex(RuntimeError, "may run once"):
                rotate()
        self.assertEqual(api.call_count, 1)

    def test_stopped_server_has_no_rotation(self):
        self.server.poll.return_value = 0
        with patch("provision_openlist.api") as api:
            rotate = new_reader_rotation(15626, "opaque-fixture-token", self.identity, self.server)
            with self.assertRaisesRegex(RuntimeError, "owned server"):
                rotate()
            api.assert_not_called()
