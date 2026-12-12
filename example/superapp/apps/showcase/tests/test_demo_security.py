"""The demo account's sign-in security (services/demo_security.py) and the example's two ways to run.

`manage.py test` runs on Django's user, without the authentication app; these tests need it:
`EXAMPLE_AUTHENTICATION=on .venv/bin/python manage.py test superapp.apps.showcase.tests.test_demo_security`."""

import os
from io import StringIO
from unittest import skipIf, skipUnless

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from ..services import demo_security, seed

WITH_AUTHENTICATION = apps.is_installed("allauth.mfa")


class ExampleModesTests(TestCase):
    @skipIf(os.environ.get("EXAMPLE_AUTHENTICATION") == "on", "the authentication app was asked for")
    def test_tests_run_on_djangos_user_unless_asked(self):
        self.assertFalse(apps.is_installed("superapp.apps.authentication"))
        self.assertEqual(get_user_model()._meta.label, "auth.User")
        self.assertIsNone(demo_security.seed_security(seed.demo_account()))

    @override_settings(DEBUG=True)  # the dev login works only with DEBUG on
    def test_the_dev_login_finds_the_demo_account_by_its_sign_in_field(self):
        demo = seed.demo_account()
        response = self.client.get("/portal/?dev-login=1", REMOTE_ADDR="127.0.0.1")
        self.assertRedirects(response, "/portal/", fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), demo.pk)


@skipUnless(WITH_AUTHENTICATION, "needs the authentication app: EXAMPLE_AUTHENTICATION=on")
@override_settings(DEFAULT_LOGIN_EMAIL="demo@example.com", DEFAULT_LOGIN_PASSWORD="demo-pass")
class DemoSecurityTests(TestCase):
    def setUp(self):
        self.user = seed.demo_account()
        self.made = demo_security.seed_security(self.user)

    def test_an_app_passkeys_codes_google_and_a_second_session_all_marked(self):
        from allauth.mfa.models import Authenticator
        from allauth.socialaccount.models import SocialAccount, SocialApp
        from allauth.usersessions.models import UserSession

        kinds = sorted(Authenticator.objects.filter(user=self.user).values_list("type", flat=True))
        self.assertEqual(kinds, ["recovery_codes", "totp", "webauthn", "webauthn"])
        self.assertTrue(all(row.data["demo"] for row in Authenticator.objects.filter(user=self.user)))
        self.assertEqual(len(self.made.totp_secret), 32)
        self.assertEqual(len(self.made.recovery_codes), 10)
        account = SocialAccount.objects.get(user=self.user)
        self.assertTrue(account.extra_data["demo"])
        self.assertTrue(account.extra_data["email"].endswith("@google.example"))
        self.assertTrue(SocialApp.objects.get(provider="google").settings["demo"])
        session = UserSession.objects.get(user=self.user, ip=demo_security.SECOND_SESSION_IP)
        self.assertTrue(session.data["demo"])
        self.assertTrue(self.user.emailaddress_set.get(primary=True).verified)

    def test_the_passkeys_are_read_by_allauth_yet_none_can_answer(self):
        from allauth.mfa.models import Authenticator

        from superapp.apps.authentication.passkey_stored import key_of

        keys = Authenticator.objects.filter(user=self.user, type=Authenticator.Type.WEBAUTHN)
        names = {key.wrap().name: key.wrap().is_passwordless for key in keys}
        self.assertEqual(names, {"Demo MacBook Touch ID": True, "Demo YubiKey 5C": False})
        self.assertTrue(all(key_of(key, say=False) is not None for key in keys))

    def test_seeding_again_keeps_the_secret_and_the_codes(self):
        from allauth.mfa.models import Authenticator
        from allauth.usersessions.models import UserSession

        again = demo_security.seed_security(seed.demo_account())
        self.assertEqual(again, self.made)
        self.assertEqual(Authenticator.objects.filter(user=self.user).count(), 4)
        self.assertEqual(UserSession.objects.filter(user=self.user).count(), 1)

    def test_the_demo_google_app_is_offered_nowhere(self):
        from allauth.socialaccount.adapter import get_adapter

        request = RequestFactory().get("/")
        self.assertEqual(get_adapter(request).list_providers(request), [])
        account = self.user.socialaccount_set.get()
        self.assertEqual(account.get_provider(request).name, "Google")  # Personal details still shows the account

    def test_seed_showcase_prints_what_the_second_step_takes(self):
        out = StringIO()
        call_command("seed_showcase", "--days", "1", "--customers", "2", stdout=out)
        self.assertIn(f"authenticator app secret {self.made.totp_secret}", out.getvalue())
        self.assertIn(self.made.recovery_codes[0], out.getvalue())


@skipUnless(WITH_AUTHENTICATION, "needs the authentication app: EXAMPLE_AUTHENTICATION=on")
@override_settings(DEFAULT_LOGIN_EMAIL="demo@example.com", DEFAULT_LOGIN_PASSWORD="demo-pass")
class DemoSignInTests(TestCase):
    """allauth's sign-in form comes filled in with the demo account (demo_login.py), with DEBUG on only."""

    def setUp(self):
        seed.demo_account()

    @override_settings(DEBUG=True)
    def test_filled_in_with_debug_on_and_it_signs_in(self):
        page = self.client.get(reverse("account_login"))
        self.assertContains(page, 'value="demo@example.com"')
        self.assertContains(page, 'value="demo-pass"')
        response = self.client.post(reverse("account_login"), {"login": "demo@example.com", "password": "demo-pass"})
        self.assertEqual(response.status_code, 302)  # on to the next step (no second factor seeded here)

    def test_empty_with_debug_off(self):
        page = self.client.get(reverse("account_login"))
        self.assertNotContains(page, 'value="demo@example.com"')
        self.assertNotContains(page, 'value="demo-pass"')
