from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from daybook.journal.forms import SignupForm


class SignInView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True


class SignOutView(LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, "You are signed out.")
        return response


class PasswordView(PasswordChangeView):
    template_name = "registration/password_change.html"
    success_url = reverse_lazy("journal:entries")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Your password was changed.")
        return response


def signup(request):
    if not settings.DAYBOOK_ALLOW_SIGNUP:
        raise Http404("Sign-up is turned off.")
    if request.user.is_authenticated:
        return redirect("journal:entries")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, f"Welcome, {user.get_username()}! This is your journal.")
        return redirect("journal:entries")
    return render(request, "registration/signup.html", {"form": form})
