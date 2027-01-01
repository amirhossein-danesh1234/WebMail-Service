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
        self.assertContains(response, "/login/?legacy=1")
        self.assertNotContains(response, 'type="password"')
        client.cookies["__Host-kapa_preferred"] = "accounts"
        self.assertEqual(client.get("/login/", secure=True, HTTP_HOST=host).url, "/kapa-account/start/?auto=1")
        self.assertContains(client.get("/login/?choose=1", secure=True, HTTP_HOST=host), "/login/?legacy=1")
        response = client.get("/login/?legacy=1", secure=True, HTTP_HOST=host)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/kapa-account/start/")

from django.contrib.auth.models import User
from django.test import TestCase
from .models import KapaMemberLink


@override_settings(MANAGED_KAPPA=True, ADMIN_HOST="mail-admin.kappaut.ir",
                   ALLOWED_HOSTS=["mail.kappaut.ir"])
class MailMemberLinkTests(TestCase):
    @patch.dict(os.environ, {"KAPA_MAIL_BRIDGE_KEY": "a" * 43})
    @patch("mailboxes.kapa_accounts.check", return_value={"subject": "s" * 32, "username":"sample"})
    def test_link_requires_legacy_session_and_confirmation(self, check):
        user = User.objects.create_user(username="legacy-user")
        client = Client(enforce_csrf_checks=True)
        host = "mail.kappaut.ir"
        client.cookies["__Host-kapa_mail_member_flow"] = "x" * 43
        self.assertEqual(client.get("/kapa-account/member-link/", HTTP_HOST=host, secure=True).url, "/login/?legacy=1")
        params = {"code": "c" * 43}
        self.assertEqual(client.get("/kapa-account/member-finish/", params, HTTP_HOST=host, secure=True).status_code, 403)
        self.assertFalse(KapaMemberLink.objects.exists())
        client.force_login(user)
        invitation = client.get("/", HTTP_HOST=host, secure=True, HTTP_ACCEPT="text/html")
        self.assertContains(invitation, "kapa-migration")
        client.cookies["__Host-kapa_mail_member_flow"] = "x" * 43
        response = client.get("/kapa-account/member-finish/", params, HTTP_HOST=host, secure=True)
        path = "/kapa-account/member-link/"
        self.assertEqual(response.url, path)
        self.assertFalse(KapaMemberLink.objects.exists())
        def confirmation():
            view = client.get(path, HTTP_HOST=host, secure=True)
            self.assertContains(view, "@sample")
            self.assertEqual(view["Referrer-Policy"], "same-origin")
            return dict(link_id=view.context["link_id"], csrfmiddlewaretoken=str(view.context["csrf_token"]))
        def submit(fields, origin="https://mail.kappaut.ir", choice="yes"):
            return client.post(path, dict(fields, choice=choice), HTTP_HOST=host, secure=True, HTTP_ORIGIN=origin).status_code
        fields = confirmation()
        self.assertEqual(submit(fields, "null"), 403)
        self.assertEqual(submit(fields, "https://outside.invalid"), 403)
        self.assertEqual(submit({"link_id":fields["link_id"]}), 403)
        self.assertEqual(submit(fields, choice="no"), 302)
        self.assertFalse(KapaMemberLink.objects.exists())
        self.assertContains(client.get(path, HTTP_HOST=host, secure=True), "شروع دوباره")
        client.cookies["__Host-kapa_mail_member_flow"] = "x" * 43
        client.get("/kapa-account/member-finish/", params, HTTP_HOST=host, secure=True)
        self.assertEqual(submit(fields), 403)
        fields = confirmation()
        self.assertEqual(submit(fields), 302)
        self.assertEqual(KapaMemberLink.objects.get().username, "sample")
        self.assertEqual(submit(fields), 403)
        self.assertEqual(KapaMemberLink.objects.get().user_id, user.pk)
        second = Client()
        second.cookies["__Host-kapa_mail_member_flow"] = "x" * 43
        self.assertEqual(second.get("/kapa-account/member-finish/", params, HTTP_HOST=host, secure=True).status_code, 302)
        self.assertEqual(second.session["_auth_user_id"], str(user.pk))
        self.assertEqual(second.cookies["__Host-kapa_preferred"].value, "accounts")
        self.assertEqual(second.get("/login/", HTTP_HOST=host, secure=True).url, "/kapa-account/member-start/?auto=1")


@override_settings(MANAGED_KAPPA=True, ADMIN_HOST="mail-admin.kappaut.ir",
                   ALLOWED_HOSTS=["admin.kappaut.ir","mail.kappaut.ir"])
class DashboardMailTests(TestCase):
    @patch("mailboxes.kapa_accounts.check")
    def test_dashboard_scope_origin_csrf_and_revocation(self, check):
        c = Client(enforce_csrf_checks=True)
        host = {"secure":True, "HTTP_HOST":"admin.kappaut.ir"}
        root = "/admin/mail/"
        self.assertEqual(c.get(root, **host).status_code, 302)
        c.cookies["__Host-kapa_admin"] = "z" * 43
        check.return_value = None
        self.assertEqual(c.get(root, **host).status_code, 403)
        check.return_value = {"subject":"s"*32}
        self.assertContains(c.get(root, **host), root+"people/new/")
        self.assertContains(c.get(root+"mailboxes/new/", **host), "local_part")
        action = root+"people/new/"
        form = c.get(action, **host)
        data = {"username":"tester","full_name":"Test Member","password":"only-for-tests"}
        self.assertEqual(c.post(action, data, HTTP_ORIGIN="https://admin.kappaut.ir", **host).status_code,403)
        data["csrfmiddlewaretoken"] = str(form.context["csrf_token"])
        self.assertEqual(c.post(action, data, HTTP_ORIGIN="https://mail.kappaut.ir", **host).status_code,403)
        self.assertEqual(c.post(action, data, HTTP_ORIGIN="https://admin.kappaut.ir", **host).url,root)
        person = User.objects.get(username="tester")
        self.assertFalse(person.is_staff)
        self.assertContains(c.get(root+"people/"+str(person.pk)+"/", **host), "tester")
        self.assertNotEqual(c.get(root+"seminar-mail/", **host).status_code,200)
        owner = User.objects.create_superuser(username="sample-admin")
        with patch("mailboxes.kapa_accounts.mapped_user",return_value=owner):
            self.assertContains(c.get(root+"seminar-mail/", **host), "nonce")
        self.assertEqual(c.get(root,secure=True,HTTP_HOST="mail.kappaut.ir").status_code,404)
        check.return_value = None
        self.assertEqual(c.post(action, data, HTTP_ORIGIN="https://admin.kappaut.ir", **host).status_code,403)
