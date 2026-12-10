"""Testy serverových admin operácií (bez reálnej siete)."""

import unittest

import admin_cloud


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status
        self.text = str(payload)

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class CloudTestBase(unittest.TestCase):
    """Spoločné prepnutie admin_cloud na falošnú sieť."""

    def setUp(self):
        self._old_request = admin_cloud.http_request
        self._old_get = admin_cloud.get_setting
        self._old_save = admin_cloud.save_setting
        self._old_token = admin_cloud.id_token
        self.settings = {}
        admin_cloud.get_setting = (
            lambda key, default=None: self.settings.get(key, default))
        admin_cloud.save_setting = (
            lambda key, value: self.settings.__setitem__(key, value))
        admin_cloud.id_token = lambda: "token-123"
        admin_cloud.clear_cache()

    def tearDown(self):
        admin_cloud.http_request = self._old_request
        admin_cloud.get_setting = self._old_get
        admin_cloud.save_setting = self._old_save
        admin_cloud.id_token = self._old_token
        admin_cloud.clear_cache()


class AdminCloudTest(CloudTestBase):
    def test_base_url_setting(self):
        self.assertFalse(admin_cloud.configured())
        admin_cloud.set_base_url("https://example.test/fn/")
        self.assertEqual(admin_cloud.base_url(), "https://example.test/fn")
        self.assertTrue(admin_cloud.configured())

    def test_call_requires_base_url(self):
        with self.assertRaises(admin_cloud.CloudAdminError):
            admin_cloud.call("listUsers", {})

    def test_call_sends_token_and_data(self):
        admin_cloud.set_base_url("https://example.test/fn")
        captured = {}

        def fake_request(method, url, headers=None, json=None, timeout=None):
            captured.update({"method": method, "url": url, "headers": headers,
                             "json": json})
            return FakeResponse({"result": {"users": [{"uid": "u1"}]}})

        admin_cloud.http_request = fake_request
        result = admin_cloud.list_users()
        self.assertTrue(result[0])
        self.assertEqual(result[1], [{"uid": "u1"}])
        self.assertEqual(captured["url"], "https://example.test/fn/listUsers")
        self.assertIn("token-123", captured["headers"]["Authorization"])
        self.assertEqual(captured["json"], {"data": {"limit": 1000}})

    def test_error_payload_becomes_message(self):
        admin_cloud.set_base_url("https://example.test/fn")
        admin_cloud.http_request = lambda *a, **k: FakeResponse(
            {"error": {"message": "Nemáš admin rolu."}}, status=403)
        ok, _data, error = admin_cloud._ok("getAuditLog", {})
        self.assertFalse(ok)
        self.assertIn("Nemáš admin rolu.", error)

    def test_http_error_without_json_is_friendly(self):
        admin_cloud.set_base_url("https://example.test/fn")
        admin_cloud.http_request = lambda *a, **k: FakeResponse(
            ValueError("not json"), status=500)
        with self.assertRaises(admin_cloud.CloudAdminError):
            admin_cloud.call("listUsers", {})

    def test_unknown_operation_is_rejected(self):
        admin_cloud.set_base_url("https://example.test/fn")
        with self.assertRaises(admin_cloud.CloudAdminError):
            admin_cloud.call("dropDatabase", {})

    def test_missing_token_is_reported(self):
        admin_cloud.set_base_url("https://example.test/fn")
        admin_cloud.id_token = lambda: (_ for _ in ()).throw(
            admin_cloud.CloudAdminError("Nie si prihlásený."))
        ok, _data, error = admin_cloud._ok("listUsers", {})
        self.assertFalse(ok)
        self.assertIn("prihlásený", error)


class AdminCloudRoleTest(CloudTestBase):
    """Rola sa zisťuje serverom (whoAmI), nie Firestore z desktopu."""

    def setUp(self):
        super().setUp()
        self.calls = []
        self.settings[admin_cloud.SETTING_KEY] = "https://example.test/fn"

    def _serve(self, payload, status=200):
        def fake_request(method, url, headers=None, json=None, timeout=None):
            self.calls.append((url, json))
            return FakeResponse(payload, status=status)

        admin_cloud.http_request = fake_request

    def test_roles_come_from_server_and_are_cached(self):
        self._serve({"result": {"email": "A@B.sk", "role": "owner"}})
        self.assertTrue(admin_cloud.is_admin("a@b.sk"))
        self.assertTrue(admin_cloud.is_owner("a@b.sk"))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][0], "https://example.test/fn/whoAmI")
        self.assertTrue(admin_cloud.is_owner("A@B.SK"))

    def test_plain_user_has_no_role(self):
        self._serve({"result": {"email": "user@b.sk", "role": ""}})
        self.assertFalse(admin_cloud.is_admin("user@b.sk"))
        self.assertFalse(admin_cloud.is_owner("user@b.sk"))

    def test_role_of_another_email_is_ignored(self):
        self._serve({"result": {"email": "owner@b.sk", "role": "owner"}})
        self.assertFalse(admin_cloud.is_admin("user@b.sk"))
        self.assertFalse(admin_cloud.is_owner("user@b.sk"))
        self.assertTrue(admin_cloud.is_admin("owner@b.sk"))

    def test_server_error_means_no_role(self):
        def broken(*_args, **_kwargs):
            raise ConnectionError("offline")

        admin_cloud.http_request = broken
        self.assertFalse(admin_cloud.is_admin("a@b.sk"))
        self.assertFalse(admin_cloud.is_owner("a@b.sk"))

    def test_base_url_change_clears_cached_role(self):
        self._serve({"result": {"email": "a@b.sk", "role": "admin"}})
        self.assertTrue(admin_cloud.is_admin("a@b.sk"))
        admin_cloud.set_base_url("https://example.test/fn")
        self.assertTrue(admin_cloud.is_admin("a@b.sk"))
        self.assertEqual(len(self.calls), 2)

    def test_send_reset_email_uses_server(self):
        self._serve({"result": {"ok": True}})
        ok, message = admin_cloud.send_reset_email("User@B.sk")
        self.assertTrue(ok)
        self.assertIn("user@b.sk", message.lower())
        self.assertEqual(self.calls[0][0],
                         "https://example.test/fn/sendResetEmail")
        self.assertEqual(self.calls[0][1], {"data": {"email": "User@B.sk"}})

    def test_send_reset_email_rejects_bad_address_locally(self):
        self._serve({"result": {"ok": True}})
        ok, _message = admin_cloud.send_reset_email("nie-email")
        self.assertFalse(ok)
        self.assertEqual(self.calls, [])

    def test_send_reset_email_reports_server_error(self):
        self._serve({"error": {"message": "Server nemá nastavený "
                                          "FIREBASE_WEB_API_KEY."}}, status=400)
        ok, message = admin_cloud.send_reset_email("user@b.sk")
        self.assertFalse(ok)
        self.assertIn("FIREBASE_WEB_API_KEY", message)


class AdminDelegationTest(unittest.TestCase):
    """admin.py musí ísť cez server, keď je nastavený."""

    def test_admin_uses_cloud_when_configured(self):
        import admin

        class FakeCloud:
            configured = staticmethod(lambda: True)
            list_users = staticmethod(
                lambda: (True, [{"uid": "u1"}], None))
            list_admins = staticmethod(
                lambda: (True, [{"email": "a@b.sk", "role": "owner"}], None))
            add_admin = staticmethod(lambda email, role="admin": (True, "ok"))
            is_admin = staticmethod(lambda email: email == "a@b.sk")
            is_owner = staticmethod(lambda email: email == "a@b.sk")
            send_reset_email = staticmethod(lambda email: (True, "poslane"))

        old = admin.admin_cloud
        admin.admin_cloud = FakeCloud
        try:
            self.assertEqual(admin.backend(), "cloud")
            self.assertEqual(admin.list_users(), [{"uid": "u1"}])
            ok, rows, _error = admin.list_admins_result()
            self.assertTrue(ok)
            self.assertEqual(rows[0]["email"], "a@b.sk")
            self.assertEqual(admin.add_admin("x@y.sk"), (True, "ok"))
            self.assertTrue(admin.is_admin("a@b.sk"))
            self.assertFalse(admin.is_admin("c@d.sk"))
            self.assertTrue(admin.is_owner("a@b.sk"))
            self.assertEqual(admin.send_reset_email("a@b.sk"), (True, "poslane"))
        finally:
            admin.admin_cloud = old

    def test_cloud_role_errors_do_not_break_ui(self):
        import admin

        class BrokenCloud:
            configured = staticmethod(lambda: True)
            is_admin = staticmethod(
                lambda email: (_ for _ in ()).throw(RuntimeError("boom")))
            is_owner = staticmethod(
                lambda email: (_ for _ in ()).throw(RuntimeError("boom")))

        old = admin.admin_cloud
        admin.admin_cloud = BrokenCloud
        try:
            self.assertFalse(admin.is_admin("a@b.sk"))
            self.assertFalse(admin.is_owner("a@b.sk"))
        finally:
            admin.admin_cloud = old

    def test_admin_stays_local_without_server(self):
        import admin

        class NoCloud:
            configured = staticmethod(lambda: False)

        old = admin.admin_cloud
        admin.admin_cloud = NoCloud
        try:
            self.assertEqual(admin.backend(), "local")
        finally:
            admin.admin_cloud = old


if __name__ == "__main__":
    unittest.main()
