from django.conf import settings
from django.http import HttpResponseNotFound
from django.shortcuts import redirect

from . import kapa_accounts


class BoundariesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(':')[0]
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
