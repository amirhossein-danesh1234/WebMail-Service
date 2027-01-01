from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from mailboxes import baazargaan, campaign_views, kapa_accounts, managed, views

urlpatterns = [
    path('kapa-account/member-start/', kapa_accounts.member_start),
    path('kapa-account/member-finish/', kapa_accounts.member_finish),
    path('kapa-account/member-link/', kapa_accounts.member_link),
    path('kapa-account/start/', kapa_accounts.start),
    path('kapa-account/callback/', kapa_accounts.callback),
    path('baazargaan/new/', baazargaan.mailbox_create, name='baazargaan_mailbox_create'),
    path('baazargaan/', baazargaan.mailboxes, name='baazargaan_mailboxes'),
    path('healthz', views.health),
    path('seminar-mail/', campaign_views.seminar_mail, name='kappa_seminar_mail'),
    path('seminar-mail/<uuid:campaign_id>/', campaign_views.campaign_detail, name='kappa_seminar_detail'),
    path('seminar-mail/<uuid:campaign_id>/update/', campaign_views.campaign_update, name='kappa_seminar_update'),
    path('mailboxes/new/', managed.mailbox_create, name='kappa_mailbox_create'),
    path('people/new/', managed.person_edit, name='kappa_person_create'),
    path('people/<int:user_id>/', managed.person_edit, name='kappa_person_edit'),
    path('staff-gate/', views.staff_gate),
    path('manage/login/', views.PortalLoginView.as_view(), name='admin_login'),
    path('manage/', admin.site.urls),
    path('login/', views.PortalLoginView.as_view(), name='login'),
    path('logout/', auth.LogoutView.as_view(), name='logout'),
    path('invite/<uidb64>/<token>/', auth.PasswordResetConfirmView.as_view(
        template_name='registration/invite.html', success_url='/login/'), name='password_reset_confirm'),
    path('password/', auth.PasswordChangeView.as_view(
        template_name='registration/password.html', success_url='/'), name='password_change'),
    path('', views.home, name='home'),
    path('connect/', views.connect, name='connect'),
    path('boxes/<int:box_id>/disconnect/', views.disconnect, name='disconnect'),
    path('boxes/<int:box_id>/', views.inbox, name='inbox'),
    path('boxes/<int:box_id>/compose/', views.compose, name='compose'),
    path('boxes/<int:box_id>/drafts/', views.drafts, name='drafts'),
    path('boxes/<int:box_id>/<str:folder>/<int:uid>/update/', views.message_update, name='message_update'),
    path('boxes/<int:box_id>/<str:folder>/', views.inbox, name='inbox'),
    path('boxes/<int:box_id>/<str:folder>/<int:uid>/', views.message, name='message'),
    path('boxes/<int:box_id>/<str:folder>/<int:uid>/html/', views.message_html, name='message_html'),
    path('boxes/<int:box_id>/<str:folder>/<int:uid>/attachment/<int:part>/', views.attachment, name='attachment'),
]
