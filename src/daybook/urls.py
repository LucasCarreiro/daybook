from django.contrib import admin
from django.urls import include, path

from daybook.journal import accounts

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", accounts.SignInView.as_view(), name="login"),
    path("accounts/logout/", accounts.SignOutView.as_view(), name="logout"),
    path("accounts/signup/", accounts.signup, name="signup"),
    path("accounts/password/", accounts.PasswordView.as_view(), name="password_change"),
    path("", include("daybook.journal.urls")),
]
