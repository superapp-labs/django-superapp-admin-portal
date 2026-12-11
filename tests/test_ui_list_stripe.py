"""The theme's list page (themes/stripe/DESIGN_SYSTEM.md §10, ui/admin.py, ui/table.py): saved views as count cards
counted in one query and cached safely, filter chips read from the URL, the empty and filtered-empty states, the
pagination, the table's column kinds and dates, and a query count that doesn't grow with the rows."""

import datetime as dt
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.db import connection
from django.test import RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from ..ui import admin as ui_admin
from ..ui import table
from .urls_list import tenant_site

URLS = "superapp.apps.admin_portal.tests.urls_list"


def _user(name, **flags):
    user_model = get_user_model()
    value = f"{name}@example.com" if "email" in user_model.USERNAME_FIELD else name
    return user_model.objects.create(**{user_model.USERNAME_FIELD: value, "is_active": True, **flags})


@override_settings(ROOT_URLCONF=URLS)
class CountCardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = _user("cards", is_staff=True, is_superuser=True)
        for name in ("Editor A", "Editor B", "Reader A", "Other"):
            Group.objects.create(name=name)

    def _changelist(self, tenant="", query=""):
        request = RequestFactory().get("/", {"q": query} if query else {})
        request.user = self.user
        request.tenant = tenant
        return tenant_site._registry[Group].get_changelist_instance(request)

    def test_every_count_in_one_query(self):
        cl = self._changelist()
        with CaptureQueriesContext(connection) as queries:
            cards = cl.ui_views()
        self.assertEqual(len(queries), 1)
        self.assertEqual([(card["label"], card["count"]) for card in cards], [("All", 4), ("Editors", 2), ("Readers", 1)])

    def test_the_counts_follow_the_search(self):
        cards = self._changelist(query="Editor").ui_views()
        self.assertEqual([card["count"] for card in cards], [2, 2, 0])

    def test_cached_counts_never_cross_scopes(self):
        # The same person in two organisations: get_queryset scopes the rows per request, so the key must too.
        with mock.patch.object(ui_admin, "SLOW_COUNT_SECONDS", 0):
            editors = self._changelist(tenant="Editor").ui_views()
            readers = self._changelist(tenant="Reader").ui_views()
            again = self._changelist(tenant="Editor")
            with CaptureQueriesContext(connection) as queries:
                cached = again.ui_views()
        self.assertEqual(editors[0]["count"], 2)
        self.assertEqual(readers[0]["count"], 1)
        self.assertEqual(cached[0]["count"], 2)
        self.assertEqual(len(queries), 0)  # from the cache, under its own scope's key

    def test_fast_counts_are_not_cached(self):
        self._changelist().ui_views()
        Group.objects.create(name="Editor C")
        self.assertEqual(self._changelist().ui_views()[1]["count"], 3)
