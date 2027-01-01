import os
from unittest.mock import patch

from django.test import Client, SimpleTestCase, override_settings


@override_settings(MANAGED_KAPPA=True, ADMIN_HOST="mail-admin.kappaut.ir",
                   ALLOWED_HOSTS=["mail-admin.kappaut.ir", "mail.kappaut.ir"])
class KapaAccountsBoundaryTests(SimpleTestCase):
    @patch.dict(os.environ, {"KAPA_MAIL_BRIDGE_KEY": "a" * 43})
    def test_login_is_bound_to_mail_admin_host(self):
        client = Client()
        host = "mail-admin.kappaut.ir"
        response = client.get("/kapa-account/start/", secure=True, HTTP_HOST=host)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("https://admin.kappaut.ir/admin/dashboard?mail="))
        self.assertTrue(response.cookies["__Host-kapa_mail_flow"]["httponly"])
        response = client.get("/kapa-account/start/", secure=True, HTTP_HOST="mail.kappaut.ir")
        self.assertEqual(response.status_code, 404)

    @patch.dict(os.environ, {"KAPA_MAIL_BRIDGE_KEY": "a" * 43})
    @patch("mailboxes.kapa_accounts.check")
    def test_callback_without_browser_cookie_and_legacy_fallback(self, check):
        client = Client()
        host = "mail-admin.kappaut.ir"
        response = client.get("/kapa-account/callback/", {"code": "x" * 43}, secure=True, HTTP_HOST=host)
        self.assertEqual(response.status_code, 403)
        check.assert_not_called()
        response = client.get("/login/", secure=True, HTTP_HOST=host)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/kapa-account/start/")
