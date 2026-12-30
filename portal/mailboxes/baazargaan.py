from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, HttpResponseNotFound
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from . import provision

GROUP = 'Baazargaan mailbox managers'
DOMAIN = 'baazargaan.com'
SOCKET_PATH = '/run/baazargaan-mailbox-create.sock'


class MailboxForm(forms.Form):
    local_part = forms.CharField(label='نام صندوق', max_length=64 + len('@' + DOMAIN),
                                 widget=forms.TextInput(attrs={'placeholder': 'info', 'dir': 'ltr'}))
    password = forms.CharField(
        label='رمز صندوق', min_length=12, max_length=64, strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password', 'dir': 'ltr'}),
    )

    def clean_local_part(self):
        name = self.cleaned_data['local_part'].lower().removesuffix('@' + DOMAIN)
        if not provision.valid_local_part(name):
            raise forms.ValidationError('نام صندوق معتبر نیست.')
        return name

    def clean_password(self):
        password = self.cleaned_data['password']
        if not password.isprintable():
            raise forms.ValidationError('رمز باید از نویسه‌های قابل چاپ تشکیل شود.')
        return password


@sensitive_post_parameters('password')
@require_http_methods(['GET'])
def mailboxes(request):
    return manage(request)


@sensitive_post_parameters('password')
@require_http_methods(['GET', 'POST'])
def mailbox_create(request):
    return manage(request, create=True)


def manage(request, create=False):
    if settings.MANAGED_KAPPA or request.get_host().split(':')[0] != settings.ADMIN_HOST:
        return HttpResponseNotFound()
    return authorized(request, create)


@login_required
def authorized(request, create):
    if not request.user.groups.filter(name=GROUP).exists():
        return HttpResponseForbidden()
    if not create:
        try:
            names = provision.list_mailboxes(SOCKET_PATH)
        except (OSError, ValueError):
            names = None
        return render(request, 'baazargaan_mailboxes.html', {'mailboxes': names, 'domain': DOMAIN})
    form = MailboxForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        name = form.cleaned_data['local_part']
        try:
            result = provision.request_creation(name, form.cleaned_data['password'], SOCKET_PATH)
        except OSError:
            result = 'unavailable'
        if result == 'created':
            messages.success(request, f'{name}@{DOMAIN} ساخته شد.')
            return redirect('baazargaan_mailboxes')
        if result == 'exists':
            form.add_error('local_part', 'این صندوق از قبل وجود دارد.')
        else:
            form.add_error(None, 'ساخت صندوق انجام نشد. وضعیت را بررسی و دوباره تلاش کنید.')
    return render(request, 'baazargaan_mailbox_create.html', {'form': form, 'domain': DOMAIN})
