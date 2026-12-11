"""Personal settings (settings_groups/personal.py): everyone's own profile, appearance and notification preferences,
one Save."""

from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from ..audit.models import AuditEvent
from ..notifications import Kind, notify
from ..notifications.models import NotificationPreference
from ..settings_groups.personal import profile_fields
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
        self.assertContains(page, "ada@example.com")  # shown, not a field
        self.assertNotContains(page, 'name="profile-email"')
        self.assertNotContains(page, "Change in account settings")  # the example has no account pages
        self.assertContains(page, 'name="appearance-theme" value="system"')  # nothing chosen yet: System
        self.assertNotContains(page, 'name="profile-username"')  # the sign-in name is shown, never changed here
        self.assertContains(page, ">Save<", count=1, html=False)

    def test_one_save_stores_all_three(self):
        response = self.client.post(reverse(PAGE), _data())
        self.assertRedirects(response, reverse(PAGE), fetch_redirect_response=False)
        self.ada.refresh_from_db()
        self.assertEqual((self.ada.first_name, self.ada.last_name), ("Ada", "Lovelace"))
        self.assertEqual(
            preferences.stored(self.ada), {"theme": "dark", "density": "compact", "motion": "reduced", "language": "de"}
        )
        prefs = {p.kind: (p.in_app, p.email) for p in NotificationPreference.objects.filter(user=self.ada)}
        self.assertEqual(prefs, {"action_required": (True, False), "update": (False, True)})
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "de")
        event = AuditEvent.objects.get(action="account.profile_changed")
        self.assertEqual(event.details["fields"], ["First name", "Last name"])
        page = self.client.get(reverse(PAGE))
        self.assertEqual(page.context["status"], "saved")
        self.assertContains(page, 'data-ui-theme="dark"')  # the next page starts dark
        self.assertContains(page, 'data-density="compact"')

    def test_notify_respects_what_was_saved(self):
        self.client.post(reverse(PAGE), _data())
        self.assertEqual(notify(self.ada, "An update"), [])
        self.assertEqual(len(notify(self.ada, "Do something", kind=Kind.ACTION_REQUIRED)), 1)

    def test_wrong_values_are_shown_and_nothing_is_saved(self):
        response = self.client.post(reverse(PAGE), _data(**{"appearance-theme": "pink"}))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Couldn't save", status_code=400)
        self.assertContains(response, "Select a valid choice.", status_code=400)
        self.ada.refresh_from_db()
        self.assertEqual(self.ada.first_name, "")
        self.assertFalse(UserPreference.objects.filter(user=self.ada).exists())
        self.assertFalse(NotificationPreference.objects.exists())

    def test_the_sign_in_name_and_the_email_are_not_changed_here(self):
        self.client.post(reverse(PAGE), _data(**{"profile-username": "root", "profile-email": "thief@example.net"}))
        self.ada.refresh_from_db()
        self.assertEqual((self.ada.get_username(), self.ada.email), ("ada", "ada@example.com"))
        self.assertEqual(self.ada.first_name, "Ada")  # the names still save

    def test_the_sign_in_field_is_never_in_the_form_whatever_it_is(self):
        user_model = get_user_model()
        self.assertEqual(profile_fields(user_model), ["first_name", "last_name"])
        for sign_in in ("email", "first_name"):
            with self.subTest(sign_in), mock.patch.object(user_model, "USERNAME_FIELD", sign_in):
                found = profile_fields(user_model)
                self.assertNotIn(sign_in, found)
                self.assertNotIn("email", found)
        page = self.client.get(reverse(PAGE))
        self.assertNotIn(user_model.USERNAME_FIELD, page.context["forms"]["profile"].fields)

    @override_settings(
        UNFOLD={**settings.UNFOLD, "ACCOUNT": {"navigation": [{"title": "Account", "link": "/accounts/email/"}]}}
    )
    def test_the_email_links_to_the_account_pages(self):
        page = self.client.get(reverse(PAGE))
        self.assertContains(
            page, '<a class="el-link" href="/accounts/email/">Change in account settings</a>', html=True
        )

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
