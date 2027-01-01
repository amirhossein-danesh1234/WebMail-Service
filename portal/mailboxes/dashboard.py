"""Only the mail tools mounted at admin.kappaut.ir/admin/mail/."""
import hashlib
from django.contrib.auth.models import AnonymousUser, User
from django.http import HttpResponseForbidden, HttpResponseNotFound
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.http import require_GET

from . import campaign_views, campaigns, kapa_accounts, managed
from .models import Mailbox, KapaMemberLink

HOST = "admin.kappaut.ir"
ROOT = "/admin/mail/"


def authorize(request):
    if not request.path.startswith(ROOT) or not request.is_secure():
        return HttpResponseNotFound()
    if request.method not in ("GET", "HEAD") and request.headers.get("Origin") != "https://" + HOST:
        return HttpResponseForbidden()
    token = request.COOKIES.get("__Host-kapa_admin", "")
    # The existing bridge rechecks expiry, the pinned owner and current mail grants.
    account = None
    if kapa_accounts.TOKEN.fullmatch(token):
        handle = hashlib.sha256(token.encode()).hexdigest()
        account = kapa_accounts.check({"handle": handle})
    if not account:
        if request.method == "GET" and not token:
            return redirect("/admin/dashboard")
        return render(request, "dashboard_denied.html", status=403)
    subject = account["subject"]
    user = kapa_accounts.mapped_user(subject)
    if not user:
        link = KapaMemberLink.objects.select_related("user").filter(
            subject=subject, user__is_staff=False, user__is_superuser=False, user__is_active=True
        ).first()
        user = link.user if link else AnonymousUser()
    # No staff session or role is minted. Only this dedicated URLconf can use this authorization.
    request.user = user
    request.mail_base = "dashboard_base.html"
    request.dashboard_mail = True
    request.urlconf = __name__
    return None


@require_GET
def index(request):
    return render(request, "dashboard_admin.html", {
        "people": User.objects.filter(is_staff=False, is_superuser=False, is_active=True)
                      .select_related("kapamemberlink").order_by("first_name", "username"),
        "mailboxes": Mailbox.objects.order_by("address"),
        "can_campaign": campaigns.can_use_campaigns(request.user),
    })


urlpatterns = [
    path("admin/mail/", index, name="home"),
    path("admin/mail/mailboxes/new/", managed.mailbox_create, name="kappa_mailbox_create"),
    path("admin/mail/people/new/", managed.person_edit, name="kappa_person_create"),
    path("admin/mail/people/<int:user_id>/", managed.person_edit, name="kappa_person_edit"),
    path("admin/mail/seminar-mail/", campaign_views.seminar_mail, name="kappa_seminar_mail"),
    path("admin/mail/seminar-mail/<uuid:campaign_id>/", campaign_views.campaign_detail, name="kappa_seminar_detail"),
    path("admin/mail/seminar-mail/<uuid:campaign_id>/update/", campaign_views.campaign_update, name="kappa_seminar_update"),
]
