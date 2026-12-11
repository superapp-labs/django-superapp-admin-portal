"""Notifications (notifications/): notify() and its preferences, the unread count's cache, marking read."""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from ..notifications import Kind, mark_read, notify, recent, unread_count
from ..notifications.models import Notification, NotificationPreference
from ..notifications.services import CACHE_NAME, preferences_of, save_preferences
from ..ui import shell

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "notifications"}}


def _user(name, **flags):
    user_model = get_user_model()
    value = f"{name}@example.com" if "email" in user_model.USERNAME_FIELD else name
    fields = {user_model.USERNAME_FIELD: value, "is_active": True, "is_staff": True, **flags}
    if "email" in {f.name for f in user_model._meta.fields}:
        fields.setdefault("email", f"{name}@example.com")
    return user_model.objects.create(**fields)


@override_settings(CACHES=LOCMEM)
class NotifyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ada = _user("ada")
        self.bob = _user("bob")

    def test_one_person(self):
        made = notify(self.ada, "Payout failed", body="The bank refused it.", kind=Kind.ACTION_REQUIRED,
                      level="critical", link="/portal/payouts/7/")  # fmt: skip
        self.assertEqual(len(made), 1)
        found = Notification.objects.get()
        self.assertEqual((found.recipient, found.kind, found.level), (self.ada, "action_required", "critical"))
        self.assertTrue(found.is_unread)
        self.assertEqual(found.safe_link, "/portal/payouts/7/")

    def test_many_people_in_one_insert_each_once(self):
        with self.assertNumQueries(2):  # who muted the kind, the insert
            made = notify([self.ada, self.bob, self.ada], "Export ready")
        self.assertEqual([n.recipient_id for n in made], [self.ada.pk, self.bob.pk])
        made = notify(get_user_model().objects.filter(pk__in=[self.ada.pk, self.bob.pk]), "Import done")
        self.assertEqual(len(made), 2)
        self.assertEqual(notify([], "Nobody"), [])

    def test_people_who_turned_the_kind_off_get_none(self):
        NotificationPreference.objects.create(user=self.bob, kind=Kind.UPDATE, in_app=False)
        made = notify([self.ada, self.bob], "Export ready")
        self.assertEqual([n.recipient_id for n in made], [self.ada.pk])
        made = notify([self.ada, self.bob], "Verify your bank account", kind=Kind.ACTION_REQUIRED)
        self.assertEqual(len(made), 2)

    def test_wrong_values_are_refused_before_anything_is_written(self):
        for kwargs in ({"link": "https://evil.example.com/"}, {"link": "//evil.example.com/x"},
                       {"link": "javascript:alert(1)"}, {"kind": "gossip"}, {"level": "loud"}):  # fmt: skip
            with self.subTest(kwargs), self.assertRaises(ValidationError):
                notify(self.ada, "Hello", **kwargs)
        with self.assertRaises(ValidationError):
            notify(self.ada, "x" * 141)
        self.assertFalse(Notification.objects.exists())

    def test_a_link_stored_otherwise_is_never_shown(self):
        notify(self.ada, "Fine")
        Notification.objects.update(link="https://evil.example.com/")
        self.assertEqual(Notification.objects.get().safe_link, "")


@override_settings(CACHES=LOCMEM)
class UnreadCountTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ada = _user("ada")

    def test_the_count_is_kept_and_forgotten_on_every_change(self):
        self.assertEqual(unread_count(self.ada), 0)
        with self.assertNumQueries(0):
            self.assertEqual(unread_count(self.ada), 0)  # kept
        notify(self.ada, "One")
        notify(self.ada, "Two")
        self.assertEqual(unread_count(self.ada), 2)
        mark_read(self.ada, ids=[Notification.objects.order_by("id").first().pk])
        self.assertEqual(unread_count(self.ada), 1)
        mark_read(self.ada)
        self.assertEqual(unread_count(self.ada), 0)

    def test_the_shell_reads_the_same_kept_value(self):
        notify(self.ada, "One")
        unread_count(self.ada)
        kept = cache.get(shell.key(CACHE_NAME, self.ada.pk))
        self.assertEqual(kept[1].unread, 1)


@override_settings(CACHES=LOCMEM)
class MarkReadTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ada = _user("ada")
        self.bob = _user("bob")

    def test_only_the_persons_own_are_marked(self):
        mine = notify(self.ada, "Mine")[0]
        theirs = notify(self.bob, "Theirs")[0]
        self.assertEqual(mark_read(self.ada, ids=[mine.pk, theirs.pk]), 1)
        theirs.refresh_from_db()
        self.assertTrue(theirs.is_unread)
        self.assertEqual(mark_read(self.ada), 0)  # nothing left

    def test_recent_puts_unread_action_required_first(self):
        notify(self.ada, "Old action", kind=Kind.ACTION_REQUIRED)
        notify(self.ada, "Update")
        done = notify(self.ada, "Done action", kind=Kind.ACTION_REQUIRED)[0]
        mark_read(self.ada, ids=[done.pk])
        self.assertEqual([n.title for n in recent(self.ada)], ["Old action", "Done action", "Update"])
        self.assertEqual([n.title for n in recent(self.ada, kind=Kind.UPDATE)], ["Update"])
        self.assertEqual(len(recent(self.ada, limit=1)), 1)


class PreferenceTests(TestCase):
    def test_defaults_and_saving(self):
        ada = _user("ada")
        self.assertEqual(preferences_of(ada)["update"], {"in_app": True, "email": False})
        save_preferences(ada, {"update": {"in_app": False, "email": True}})
        self.assertEqual(preferences_of(ada)["update"], {"in_app": False, "email": True})
        self.assertEqual(preferences_of(ada)["action_required"], {"in_app": True, "email": False})
        self.assertEqual(notify(ada, "Muted"), [])
