"""Bridge Kapa Accounts to explicitly mapped existing Kappa mail identities."""
import json
import os
import re
import secrets
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.http import HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .models import KapaMemberLink

COOKIE = "__Host-kapa_mail_flow"
SESSION = "kapa_mail_admin_handle"
HOST = "mail-admin.kappaut.ir"
DASHBOARD = "https://admin.kappaut.ir/admin/dashboard"
LOCAL_CHECK = "http://127.0.0.1:3100/admin/account/mail-check"
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
PREFERRED = "__Host-kapa_preferred"


def remember(response):
    # Routing preference only. Authentication still requires a verified callback.
    response.set_cookie(PREFERRED, "accounts", secure=True, httponly=True,
                        samesite="Lax", max_age=7 * 86400)
    return response


def flow_query(request, key, state):
    fields = {key: state}
    if request.GET.get("auto") == "1":
        fields["auto"] = "1"
    return urlencode(fields)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def enabled(request):
    return settings.MANAGED_KAPPA and request.get_host().split(":")[0] == HOST and bool(
        os.environ.get("KAPA_MAIL_BRIDGE_KEY")
    )


def check(fields, endpoint=LOCAL_CHECK):
    key = os.environ.get("KAPA_MAIL_BRIDGE_KEY")
    if not key or len(key) < 32:
        return None
    request = Request(
        endpoint, data=json.dumps(fields).encode(),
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
    response = redirect(DASHBOARD + "?" + flow_query(request, "mail", state))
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
        response = remember(redirect("/"))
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

MEMBER_HOST = "mail.kappaut.ir"
MEMBER_COOKIE = "__Host-kapa_mail_member_flow"
MEMBER_CHECK = "http://127.0.0.1:3100/admin/account/member-mail-check"


def member_enabled(request):
    return settings.MANAGED_KAPPA and request.get_host().split(":")[0] == MEMBER_HOST and bool(
        os.environ.get("KAPA_MAIL_BRIDGE_KEY")
    )


@require_GET
def member_start(request):
    if not member_enabled(request):
        return HttpResponseNotFound()
    state = secrets.token_urlsafe(32)
    response = redirect("/oidc/start?" + flow_query(request, "state", state))
    response.set_cookie(MEMBER_COOKIE, state, secure=True, httponly=True, samesite="Lax", max_age=300)
    return response


@require_GET
def member_finish(request):
    if not member_enabled(request):
        return HttpResponseNotFound()
    state = request.COOKIES.get(MEMBER_COOKIE, "")
    code = request.GET.get("code", "")
    result = (check({"code": code, "state": state}, endpoint=MEMBER_CHECK)
              if TOKEN.fullmatch(state) and TOKEN.fullmatch(code) else None)
    if not result:
        return HttpResponse("ورود کاپا اکانت تکمیل نشد.", status=403)
    subject = result["subject"]
    username = result.get("username")
    if not isinstance(username, str) or not 3 <= len(username) <= 64:
        return HttpResponse(status=403)
    link = KapaMemberLink.objects.select_related("user").filter(subject=subject).first()
    current = request.user
    if link and (not link.user.is_active or link.user.is_staff or
                 (current.is_authenticated and current.pk != link.user_id)):
        return HttpResponse("حساب ایمیل متصل در دسترس نیست.", status=403)
    if link:
        if not link.username:
            link.username = username
            link.save(update_fields=["username"])
        if not current.is_authenticated:
            login(request, link.user, backend="django.contrib.auth.backends.ModelBackend")
            request.session.set_expiry(180)
        response = remember(redirect("/"))
    elif current.is_authenticated and current.is_active and not current.is_staff:
        request.session["kapa_mail_link_pending"] = [subject, current.pk, int(time.time()) + 180, username, secrets.token_urlsafe(32)]
        response = redirect("/kapa-account/member-link/")
    else:
        response = render(request, "kapa_member_link.html", {"needs_legacy_login": True}, status=403)
    response.delete_cookie(MEMBER_COOKIE, samesite="Lax")
    response["Referrer-Policy"] = "no-referrer"
    return response


@require_http_methods(["GET", "POST"])
def member_link(request):
    if not member_enabled(request) or request.user.is_staff:
        return HttpResponse(status=403)
    if not request.user.is_authenticated:
        return redirect("/login/?legacy=1") if request.method == "GET" else HttpResponse(status=403)
    pending = request.session.get("kapa_mail_link_pending")
    if not pending or len(pending) != 5 or pending[1] != request.user.pk or pending[2] <= time.time():
        if request.method == "GET":
            if KapaMemberLink.objects.filter(user=request.user).exists():
                return redirect("/")
            return render(request, "kapa_member_link.html", {"expired": True})
        return HttpResponse("اعتبار پیوند حساب تمام شده است.", status=403)
    if request.method == "GET":
        response = render(request, "kapa_member_link.html", {"central_username": pending[3], "link_id": pending[4]})
        response["Referrer-Policy"] = "same-origin"
        return response
    if request.headers.get("Origin") != "https://" + MEMBER_HOST or request.POST.get("link_id") != pending[4]:
        return HttpResponse("این درخواست معتبر نیست. اتصال را دوباره آغاز کنید.", status=403)
    request.session.pop("kapa_mail_link_pending", None)
    if request.POST.get("choice") != "yes":
        return redirect("/")
    try:
        with transaction.atomic():
            link, _ = KapaMemberLink.objects.get_or_create(
                subject=pending[0], defaults={"user": request.user, "username": pending[3]}
            )
            if link.user_id != request.user.pk:
                return HttpResponse("این حساب قبلاً پیوند داده شده است.", status=409)
    except IntegrityError:
        return HttpResponse("این حساب قبلاً پیوند داده شده است.", status=409)
    return remember(redirect("/"))


def csrf_failure(request, reason=""):
    # Preserve the 403 and never repeat a write. Reload a fresh form via GET.
    if request.path == "/kapa-account/member-link/" and member_enabled(request):
        return render(request, "kapa_member_link.html", {"retry": True}, status=403)
    from django.views.csrf import csrf_failure as default_failure
    return default_failure(request, reason=reason)
