"""Example project only: allauth's sign-in form with the demo account filled in (DEFAULT_LOGIN_EMAIL /
DEFAULT_LOGIN_PASSWORD, made by seed_showcase), as admin_portal's own form does without the authentication app, and
only with DEBUG on. settings.py names it in ACCOUNT_FORMS["login"]; copier never copies example/ into a project."""

from allauth.account.forms import LoginForm
from django.conf import settings


class DemoLoginForm(LoginForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        email = getattr(settings, "DEFAULT_LOGIN_EMAIL", "")
        password = getattr(settings, "DEFAULT_LOGIN_PASSWORD", "")
        if settings.DEBUG and email and password:
            self.fields["login"].initial = email
            self.fields["password"].initial = password
            self.fields["password"].widget.render_value = True
