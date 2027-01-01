"""Bridge Kapa Accounts to explicitly mapped existing Kappa mail identities."""
import json
import os
import re
import secrets
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.http import HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect
from django.views.decorators.http import require_GET

COOKIE = "__Host-kapa_mail_flow"
SESSION = "kapa_mail_admin_handle"
HOST = "mail-admin.kappaut.ir"
DASHBOARD = "https://admin.kappaut.ir/admin/dashboard"
LOCAL_CHECK = "http://127.0.0.1:3100/admin/account/mail-check"
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def enabled(request):
    return settings.MANAGED_KAPPA and request.get_host().split(":")[0] == HOST and bool(
        os.environ.get("KAPA_MAIL_BRIDGE_KEY")
    )


def check(fields):
    key = os.environ.get("KAPA_MAIL_BRIDGE_KEY")
    if not key or len(key) < 32:
        return None
    request = Request(
        LOCAL_CHECK, data=json.dumps(fields).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                 "Host": "admin.kappaut.ir"},
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=2) as response:
            result = json.loads(response.read(4096))
            if isinstance(result, dict) and isinstance(result.get("subject"), str):
                return result
    except (URLError, OSError, ValueError):
        return None


def mapped_user(subject):
    try:
        mappings = json.loads(os.environ.get("KAPA_MAIL_SUBJECTS", "{}"))
        user_id = mappings.get(subject)
        if type(user_id) is int:
            return User.objects.filter(pk=user_id, is_active=True, is_staff=True, is_superuser=True).first()
    except (ValueError, AttributeError):
        return None


@require_GET
def start(request):
    if not enabled(request):
        return HttpResponseNotFound()
    state = secrets.token_urlsafe(32)
    response = redirect(DASHBOARD + "?" + urlencode({"mail": state}))
    response.set_cookie(COOKIE, state, secure=True, httponly=True, samesite="Lax", max_age=300)
    return response


@require_GET
def callback(request):
    if not enabled(request):
        return HttpResponseNotFound()
    state = request.COOKIES.get(COOKIE, "")
    code = request.GET.get("code", "")
    result = check({"code": code, "state": state}) if TOKEN.fullmatch(state) and TOKEN.fullmatch(code) else None
    user = mapped_user(result["subject"]) if result else None
    if not user:
        response = HttpResponse("دسترسی میل ادمین تأیید نشد.", status=403)
    else:
        logout(request)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session[SESSION] = result["handle"]
        response = redirect("/")
    response.delete_cookie(COOKIE, samesite="Lax")
    response["Referrer-Policy"] = "no-referrer"
    return response


def enforce(request):
    if not enabled(request):
        return None
    if request.path in ("/kapa-account/start/", "/kapa-account/callback/", "/logout/", "/healthz"):
        return None
    if request.path.startswith(settings.STATIC_URL):
        return None
    handle = request.session.get(SESSION)
    result = check({"handle": handle}) if handle else None
    user = mapped_user(result["subject"]) if result else None
    if user and user.pk == request.user.pk:
        return None
    if not handle:
        return None  # Existing local mail identities continue to use their own login.
    if request.user.is_authenticated:
        logout(request)
    return redirect("/kapa-account/start/") if request.method in ("GET", "HEAD") else HttpResponse(status=403)
