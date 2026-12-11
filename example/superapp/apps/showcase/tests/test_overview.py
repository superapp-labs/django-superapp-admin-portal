from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from ..services import guidance
from ..views.modules import MODULES
from . import fixtures

HTMX = {"HTTP_HX_REQUEST": "true"}


def showcase_queries(captured):
    """The queries on the showcase's own tables (the payment settings group is read once per process: left out)."""
    return [q["sql"] for q in captured if "showcase_" in q["sql"] and "showcase_paymentsettings" not in q["sql"]]


class OverviewPageTests(fixtures.FreshCache, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = fixtures.superuser()
        jane = fixtures.customer()
        now = timezone.now()
        for days in range(10):
            fixtures.payment(jane, "20.00", now - timedelta(days=days, hours=1))

    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_the_page_paints_without_computing_a_module(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse("admin:showcase_overview"))
        self.assertEqual(response.status_code, 200)
        # Only the sidebar's badges (one indexed count each) touch the showcase's tables; no module is computed.
        for sql in showcase_queries(captured):
            self.assertTrue(sql.startswith('SELECT COUNT(*) AS "__count"'), sql)
        self.assertContains(response, 'hx-trigger="load"')
        self.assertContains(response, 'hx-trigger="revealed"')
        self.assertContains(response, reverse("admin:showcase_overview_fragment", args=("metric-gross_volume",)))
        self.assertContains(response, "Date range")

    def test_every_module_answers_as_a_fragment_and_as_a_page(self):
        for key in MODULES:
            url = reverse("admin:showcase_overview_fragment", args=(key,))
            fragment = self.client.get(url, **HTMX)
            self.assertEqual(fragment.status_code, 200, key)
            self.assertNotContains(fragment, "<html", msg_prefix=key)
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200, key)
            self.assertContains(page, "Back to the overview", msg_prefix=key)

    def test_one_aggregate_query_per_module_and_none_once_cached(self):
        for key in MODULES:
            url = reverse("admin:showcase_overview_fragment", args=(key,))
            with CaptureQueriesContext(connection) as cold:
                self.client.get(url, **HTMX)
            self.assertEqual(len(showcase_queries(cold.captured_queries)), 1, key)
            with CaptureQueriesContext(connection) as warm:
                self.client.get(url, **HTMX)
            self.assertEqual(showcase_queries(warm.captured_queries), [], key)

    def test_a_repeat_with_the_etag_is_a_304_until_the_data_changes(self):
        url = reverse("admin:showcase_overview_fragment", args=("metric-gross_volume",)) + "?range=last_4_weeks"
        first = self.client.get(url, **HTMX)
        self.assertEqual(first["Cache-Control"], "private, max-age=30")
        self.assertIn("Last-Modified", first)

        with CaptureQueriesContext(connection) as captured:
            again = self.client.get(url, HTTP_IF_NONE_MATCH=first["ETag"], **HTMX)
        self.assertEqual(again.status_code, 304)
        self.assertEqual(showcase_queries(captured), [])

        with self.captureOnCommitCallbacks(execute=True):
            fixtures.payment(fixtures.customer("New Buyer"), "5.00", timezone.now())
        changed = self.client.get(url, HTTP_IF_NONE_MATCH=first["ETag"], **HTMX)
        self.assertEqual(changed.status_code, 200)
        self.assertNotEqual(changed["ETag"], first["ETag"])

    def test_filters_change_the_key_and_unknown_values_fall_back(self):
        base = reverse("admin:showcase_overview_fragment", args=("metric-gross_volume",))
        seven = self.client.get(base + "?range=last_7_days", **HTMX)
        four = self.client.get(base + "?range=last_4_weeks", **HTMX)
        odd = self.client.get(base + "?range=forever&interval=yearly", **HTMX)
        self.assertNotEqual(seven["ETag"], four["ETag"])
        self.assertEqual(odd.status_code, 200)
        self.assertEqual(odd["ETag"], seven["ETag"])  # the defaults: last 7 days, daily

    def test_unknown_module_is_404(self):
        self.assertEqual(self.client.get(reverse("admin:showcase_overview_fragment", args=("nope",))).status_code, 404)


class PermissionTests(fixtures.FreshCache, TestCase):
    def test_modules_need_their_permission(self):
        clerk = fixtures.staff("clerk@example.com", "showcase.view_payment")
        self.client.force_login(clerk)
        self.assertEqual(self.client.get(reverse("admin:showcase_overview")).status_code, 200)
        allowed = reverse("admin:showcase_overview_fragment", args=("metric-gross_volume",))
        refused = reverse("admin:showcase_overview_fragment", args=("subscriptions",))
        self.assertEqual(self.client.get(allowed, **HTMX).status_code, 200)
        self.assertEqual(self.client.get(refused, **HTMX).status_code, 403)
        self.assertNotContains(self.client.get(reverse("admin:showcase_overview")), refused)

    def test_staff_without_the_permission_cannot_open_the_overview(self):
        self.client.force_login(fixtures.staff("nobody@example.com"))
        self.assertEqual(self.client.get(reverse("admin:showcase_overview")).status_code, 403)


class RecommendationTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())

    def test_dismissing_hides_it_for_this_person(self):
        key = guidance.RECOMMENDATIONS[0].key
        url = reverse("admin:showcase_dismiss_recommendation")
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, {"recommendation": key}, **HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(self.client.get(reverse("admin:showcase_overview")), f'id="rec-{key}"')
        self.assertEqual(self.client.post(url, {"recommendation": "nope"}).status_code, 400)
