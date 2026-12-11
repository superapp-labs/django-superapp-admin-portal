"""Personal settings (settings_groups/personal.py): everyone's own profile, appearance and notification preferences,
one Save."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from ..audit.models import AuditEvent
from ..notifications import Kind, notify
from ..notifications.models import NotificationPreference
from ..ui import preferences
from ..ui.models import UserPreference

PAGE = "admin:settings_personal"


def _user(name, **flags):
    user_model = get_user_model()
    fields = {user_model.USERNAME_FIELD: name, "is_active": True, "is_staff": True, "email": f"{name}@example.com"}
    return user_model.objects.create(**{**fields, **flags})


def _data(**overrides):
    data = {
        "profile-first_name": "Ada",
        "profile-last_name": "Lovelace",
        "profile-email": "ada@example.org",
        "appearance-theme": "dark",
        "appearance-density": "compact",
        "appearance-motion": "reduced",
        "appearance-language": "de",
        "notifications-action_required_in_app": "on",
        "notifications-update_email": "on",
    }
    data.update(overrides)
    return {key: value for key, value in data.items() if value is not None}


class PersonalSettingsTests(TestCase):
    def setUp(self):
        self.ada = _user("ada")  # staff, no permission at all
        self.client.force_login(self.ada)

    def test_signed_out_people_are_sent_to_sign_in(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse(PAGE)).status_code, 302)

    def test_everyone_signed_in_sees_their_own(self):
        page = self.client.get(reverse(PAGE))
        self.assertEqual(page.status_code, 200)
        for text in ("Profile", "Appearance", "Notifications", "Stripe", "Set by the project for everyone."):
            self.assertContains(page, text)
        self.assertContains(page, 'value="ada@example.com"')
        self.assertContains(page, 'name="appearance-theme" value="system"')  # nothing chosen yet: System
        self.assertNotContains(page, 'name="profile-username"')  # the sign-in name is shown, never changed here
        self.assertContains(page, ">Save<", count=1, html=False)

    def test_one_save_stores_all_three(self):
        response = self.client.post(reverse(PAGE), _data())
        self.assertRedirects(response, reverse(PAGE), fetch_redirect_response=False)
        self.ada.refresh_from_db()
        self.assertEqual((self.ada.first_name, self.ada.email), ("Ada", "ada@example.org"))
        self.assertEqual(
            preferences.stored(self.ada), {"theme": "dark", "density": "compact", "motion": "reduced", "language": "de"}
        )
        prefs = {p.kind: (p.in_app, p.email) for p in NotificationPreference.objects.filter(user=self.ada)}
        self.assertEqual(prefs, {"action_required": (True, False), "update": (False, True)})
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "de")
        event = AuditEvent.objects.get(action="account.profile_changed")
        self.assertEqual(event.details["fields"], ["First name", "Last name", "Email address"])
        page = self.client.get(reverse(PAGE))
        self.assertEqual(page.context["status"], "saved")
        self.assertContains(page, 'data-ui-theme="dark"')  # the next page starts dark
        self.assertContains(page, 'data-density="compact"')

    def test_notify_respects_what_was_saved(self):
        self.client.post(reverse(PAGE), _data())
        self.assertEqual(notify(self.ada, "An update"), [])
        self.assertEqual(len(notify(self.ada, "Do something", kind=Kind.ACTION_REQUIRED)), 1)

    def test_wrong_values_are_shown_and_nothing_is_saved(self):
        response = self.client.post(
            reverse(PAGE), _data(**{"profile-email": "not an email", "appearance-theme": "pink"})
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Couldn't save", status_code=400)
        self.assertContains(response, "Enter a valid email address.", status_code=400)
        self.ada.refresh_from_db()
        self.assertEqual(self.ada.email, "ada@example.com")
        self.assertFalse(UserPreference.objects.filter(user=self.ada).exists())
        self.assertFalse(NotificationPreference.objects.exists())

    def test_the_sign_in_name_is_not_changed_here(self):
        self.client.post(reverse(PAGE), _data(**{"profile-username": "root"}))
        self.ada.refresh_from_db()
        self.assertEqual(self.ada.get_username(), "ada")

    def test_an_unchanged_profile_writes_no_audit_entry_and_the_browser_language_clears_the_cookie(self):
        self.client.post(reverse(PAGE), _data())
        response = self.client.post(reverse(PAGE), _data(**{"appearance-language": ""}))
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "")  # deleted
        self.assertEqual(AuditEvent.objects.filter(action="account.profile_changed").count(), 1)
        self.assertEqual(preferences.stored(self.ada)["language"], "")

    def test_changes_need_the_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.ada)
        self.assertEqual(client.post(reverse(PAGE), _data()).status_code, 403)
