"""Example project only: `?dev-login=1` signs in the demo account, so headless screenshots can open admin pages.
The account is found by the user model's sign-in field (the email with the authentication app, Django's username
otherwise), and no second step is asked: a session made here is signed in as it is.

Works only with DEBUG on and for a request from this machine (loopback); the example project is never deployed and
copier never copies it into a project."""

from ipaddress import ip_address

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.http import HttpResponseRedirect


def _from_this_machine(request) -> bool:
    try:
        return ip_address(request.META.get("REMOTE_ADDR", "")).is_loopback
    except ValueError:
        return False


class DevLoginMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if "dev-login" in request.GET and settings.DEBUG and _from_this_machine(request):
            user_model = get_user_model()
            sign_in_name = {user_model.USERNAME_FIELD: settings.DEFAULT_LOGIN_EMAIL}
            user = user_model.objects.filter(**sign_in_name, is_staff=True).first()
            if user is not None:
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                query = request.GET.copy()
                query.pop("dev-login")
                return HttpResponseRedirect(f"{request.path}?{query.urlencode()}" if query else request.path)
        return self.get_response(request)
