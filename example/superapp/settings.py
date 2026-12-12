"""Settings of the example project: a local, single-process stand-in for default-project (example/README.md).

SQLite and the local-memory cache, so it runs with `uv` alone (no Docker, PostgreSQL or Redis). Every app under
superapp/apps/ adds itself through its own settings.py, as in a real project.

The authentication app (superapp/apps/authentication, installed with copier as in a project) brings its own user
model: email sign-in, no username. admin_portal's and the showcase's tests are written for Django's user, so
`manage.py test` runs without it unless EXAMPLE_AUTHENTICATION=on (its own tests, the demo data's): its settings and
URL hooks are then empty modules, and django_superapp, which finds every app under superapp/apps/, skips it.
"""

import sys
from os import environ
from pathlib import Path
from types import ModuleType

from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = environ.get("SECRET_KEY", "example-only-not-secret")
DEBUG = environ.get("DEBUG", "true") == "true"
ALLOWED_HOSTS = ["*"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SUPERAPP_SITE_NAME = environ.get("SUPERAPP_SITE_NAME", "") or _("Acme")
# The admin's theme: the import path of a Theme, ours or one in another mini app; "unfold" to see the other built-in
# one (themes/README.md).
SUPERAPP_THEME = environ.get("SUPERAPP_THEME", "superapp.apps.admin_portal.themes.dashboard.THEME")
# The demo account the sign-in form fills in (forms/login.py), created by `manage.py seed_showcase`. Local only.
DEFAULT_LOGIN_EMAIL = environ.get("DEMO_EMAIL", "admin@example.com")
DEFAULT_LOGIN_PASSWORD = environ.get("DEMO_PASSWORD", "demo-admin-only")

INSTALLED_APPS = [
    "django_superapp",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "debug_toolbar.middleware.DebugToolbarMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "superapp.dev_login.DevLoginMiddleware",  # ?dev-login=1, DEBUG and this machine only (dev_login.py)
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "superapp.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "superapp" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.csp",
            ],
        },
    },
]
WSGI_APPLICATION = None
CSRF_FAILURE_VIEW = "superapp.apps.admin_portal.errors.csrf_failure"
# DATABASE_PATH: another SQLite file, e.g. a copy for the README screenshots (docs/screenshots/take.mjs).
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": environ.get("DATABASE_PATH", BASE_DIR / "db.sqlite3")}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
# Database sessions, so the authentication app lists where the account is signed in (allauth.usersessions) and
# Personal details shows them with Sign out.
SESSION_ENGINE = "django.contrib.sessions.backends.db"

LANGUAGE_CODE = "en"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True
LANGUAGES = (("en", _("English")), ("de", _("German")))
STATIC_URL = "/static/"
STATICFILES_DIRS = []
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"
DEBUG_TOOLBAR_CONFIG = {"SHOW_TOOLBAR_CALLBACK": lambda request: False}
X_FRAME_OPTIONS = "SAMEORIGIN"

# A fake Google app (seed_showcase's demo data) signs no one in: it shows nowhere a sign-in to Google would start.
SOCIALACCOUNT_ADAPTER = "superapp.demo_social.DemoSocialAccountAdapter"

TESTING = sys.argv[1:2] == ["test"]
environ.setdefault("EXAMPLE_AUTHENTICATION", "off" if TESTING else "on")  # the parallel test workers inherit it
if environ["EXAMPLE_AUTHENTICATION"] != "on":
    for hooks in ("settings", "urls"):
        sys.modules.setdefault(f"superapp.apps.authentication.{hooks}", ModuleType(f"authentication.{hooks}"))

from django_superapp.settings import extend_superapp_settings  # noqa: E402

from . import apps as superapp_apps  # noqa: E402

extend_superapp_settings(main_settings=globals(), superapp_apps=superapp_apps)
if "ACCOUNT_FORMS" in globals():  # the authentication app's forms, with the demo sign-in filled in (demo_login.py)
    ACCOUNT_FORMS = {**globals()["ACCOUNT_FORMS"], "login": "superapp.demo_login.DemoLoginForm"}
if "debug_toolbar" not in INSTALLED_APPS:
    INSTALLED_APPS += ["debug_toolbar"]
