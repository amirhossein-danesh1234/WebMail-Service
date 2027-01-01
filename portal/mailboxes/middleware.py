from django.conf import settings
from django.http import HttpResponseNotFound
from django.shortcuts import redirect

from . import kapa_accounts


class BoundariesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(':')[0]
        if host == "admin.kappaut.ir":
            if not settings.MANAGED_KAPPA:
                return HttpResponseNotFound()
            from . import dashboard
            response = dashboard.authorize(request)
            if response is None:
                response = self.get_response(request)
            response["Cache-Control"] = "private, no-store"
            response["Referrer-Policy"] = "same-origin"
            response["Content-Security-Policy"] = ("default-src 'none'; style-src 'self'; font-src 'self'; script-src 'self'; connect-src https://team.kappaut.ir; "
                "img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            return response
        if request.path.startswith(('/manage/', '/staff-gate/', '/mailboxes/', '/people/')) and host != settings.ADMIN_HOST:
            return HttpResponseNotFound()
        if request.path.startswith('/seminar-mail/') and not settings.MANAGED_KAPPA:
            return HttpResponseNotFound()
        if settings.MANAGED_KAPPA:
            request.kappa_portal = True
            if host == settings.ADMIN_HOST and request.path.startswith('/manage/'):
                return redirect('home') if request.method in ('GET', 'HEAD') else HttpResponseNotFound()
            if request.path == '/connect/' or request.path.startswith(('/admin/', '/webmail/')):
                return HttpResponseNotFound()
            if host == settings.ADMIN_HOST and request.path.startswith(('/boxes/', '/invite/')):
                return HttpResponseNotFound()
        request.kapa_mail_member_login = kapa_accounts.member_enabled(request)
        request.kapa_mail_account_login = kapa_accounts.enabled(request)
        if (request.method == "GET" and request.path == "/login/" and
                (request.kapa_mail_member_login or request.kapa_mail_account_login) and
                "legacy" not in request.GET):
            if ("choose" not in request.GET and
                    request.COOKIES.get(kapa_accounts.PREFERRED) == "accounts"):
                start = "member-start" if request.kapa_mail_member_login else "start"
                response = redirect("/kapa-account/" + start + "/?auto=1")
                response["Cache-Control"] = "private, no-store"
                return response
            request.kapa_choose = True
        if request.kapa_mail_member_login and request.user.is_authenticated and not request.user.is_staff:
            request.kapa_link = kapa_accounts.KapaMemberLink.objects.filter(user=request.user).first()
            if (not request.kapa_link and request.method == "GET" and
                    not request.path.startswith("/kapa-account/") and
                    "text/html" in request.headers.get("Accept", "") and
                    not request.session.get("kapa_invited")):
                request.session["kapa_invited"] = True
                request.kapa_invite = True
        response = kapa_accounts.enforce(request)
        if response is None:
            response = self.get_response(request)
        response['Cache-Control'] = 'private, no-store'
        response.headers.setdefault('Content-Security-Policy', (
            "default-src 'self'; style-src 'self'; script-src 'self'; "
            "img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; "
            "base-uri 'self'; form-action 'self'" +
            ("; connect-src 'self' https://team.kappaut.ir" if settings.MANAGED_KAPPA else "")))
        return response
