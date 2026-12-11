import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest import mock

from django.db import connection
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone, translation

from superapp.apps.admin_portal.models import DashboardLayout
from superapp.apps.admin_portal.ui.dashboard import Rows
from superapp.apps.admin_portal.ui.dashboard.registry import registered

from ..models import Customer, Payment, PaymentStatus
from ..services import guidance
from ..views.modules import MODULES
from ..widgets import DEFAULTS, PAGE
from . import fixtures

HTMX = {"HTTP_HX_REQUEST": "true"}


def widget_url(slug):
    return reverse("admin:ui_dashboard_widget", args=(PAGE, slug))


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

    def test_the_page_paints_without_computing_a_module_or_a_widget(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse("admin:showcase_overview"))
        self.assertEqual(response.status_code, 200)
        # Only the sidebar's badges (one indexed count each) touch the showcase's tables; nothing is computed.
        for sql in showcase_queries(captured):
            self.assertTrue(sql.startswith('SELECT COUNT(*) AS "__count"'), sql)
        self.assertContains(response, 'hx-trigger="load"')
        self.assertContains(response, 'hx-trigger="intersect once"')
        self.assertContains(response, reverse("admin:showcase_overview_fragment", args=("today",)))
        self.assertContains(response, widget_url("gross_volume") + "?start=")
        self.assertContains(response, "Your overview")
        self.assertContains(response, 'class="el-drp')  # the date range control
        self.assertContains(response, "Set up payments")  # the floating setup guide

    def test_the_sidebar_marks_overview_only_on_its_own_page(self):
        current = re.compile(r'<a [^>]*aria-current="page"[^>]*>.*?</a>', re.S)
        overview = self.client.get(reverse("admin:showcase_overview")).content.decode()
        self.assertIn("Overview", " ".join(current.findall(overview)))
        payments = self.client.get(reverse("admin:showcase_payment_changelist")).content.decode()
        self.assertNotIn("Overview", " ".join(current.findall(payments)))
        self.assertIn("Payments", " ".join(current.findall(payments)))

    def test_the_default_widgets_then_the_persons_own(self):
        response = self.client.get(reverse("admin:showcase_overview"))
        shown = re.findall(r'data-widget="([a-z_]+)"', response.content.decode())
        self.assertEqual(shown, list(DEFAULTS))  # Stripe's three rows of three, then two halves
        DashboardLayout.objects.create(user=self.user, page=PAGE, layout=["outstanding_invoices", "gross_volume"])
        response = self.client.get(reverse("admin:showcase_overview"))
        self.assertContains(response, 'data-widget="outstanding_invoices"')
        self.assertNotContains(response, 'data-widget="methods"')

    @override_settings(TIME_ZONE="UTC")
    def test_list_widgets_write_dates_day_first_with_a_24_hour_clock(self):
        payment = Payment(pk=1, amount=Decimal("220.00"), currency="EUR", status=PaymentStatus.FAILED,
                          created=datetime(2026, 12, 10, 14, 11, tzinfo=UTC), customer=Customer(email="ada@example.com"))  # fmt: skip
        with mock.patch("django.utils.timezone.localdate", return_value=date(2026, 12, 11)), translation.override("en"):
            html = render_to_string("showcase/widgets/payment_rows.html", {"data": Rows([payment], 1)})
        self.assertIn(">10 Dec, 14:11</time> · ada@example.com", html)

    def test_list_widgets_say_how_many_there_are_in_all(self):
        body = self.client.get(widget_url("recent_payments"), **HTMX).content.decode()
        self.assertIn("5 of", body)
        self.assertIn("10 results</a>", body)
        self.assertIn("previous period", self.client.get(widget_url("gross_volume"), **HTMX).content.decode())
        breakdown = self.client.get(widget_url("payments") + "?start=2020-01-01", **HTMX).content.decode()
        self.assertIn("el-meter is-rows", breakdown)
        for label in ("Succeeded", "Uncaptured", "Refunded", "Failed"):
            self.assertIn(label, breakdown)

    def test_the_catalogues_apply_loads_the_grid_alone(self):
        headers = {"HX-Request": "true", "HX-Target": "dashboard-grid"}
        body = self.client.get(reverse("admin:showcase_overview"), headers=headers).content.decode()
        self.assertTrue(body.lstrip().startswith('<div id="dashboard-grid"'), body[:200])
        self.assertNotIn("Today", body)

    def test_every_module_and_widget_answers_as_a_fragment_and_as_a_page(self):
        urls = [reverse("admin:showcase_overview_fragment", args=(key,)) for key in MODULES]
        urls += [widget_url(widget.slug) for widget in registered(PAGE)]
        for url in urls:
            fragment = self.client.get(url, **HTMX)
            self.assertEqual(fragment.status_code, 200, url)
            self.assertNotContains(fragment, "<html", msg_prefix=url)
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200, url)
            self.assertContains(page, "<html", msg_prefix=url)

    def test_one_aggregate_query_each_and_none_once_cached(self):
        urls = [reverse("admin:showcase_overview_fragment", args=(key,)) for key in MODULES]
        urls += [widget_url(widget.slug) for widget in registered(PAGE)]
        for url in urls:
            with CaptureQueriesContext(connection) as cold:
                self.client.get(url, **HTMX)
            self.assertEqual(len(showcase_queries(cold.captured_queries)), 1, url)
            with CaptureQueriesContext(connection) as warm:
                self.client.get(url, **HTMX)
            self.assertEqual(showcase_queries(warm.captured_queries), [], url)

    def test_a_repeat_with_the_etag_is_a_304_until_the_data_changes(self):
        url = widget_url("gross_volume") + "?start=2026-11-01&end=2026-11-28"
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
        base = widget_url("gross_volume")
        seven = self.client.get(base, **HTMX)
        four = self.client.get(base + "?start=2026-11-01&end=2026-11-28", **HTMX)
        odd = self.client.get(base + "?start=forever&interval=yearly", **HTMX)
        self.assertNotEqual(seven["ETag"], four["ETag"])
        self.assertEqual(odd.status_code, 200)
        self.assertEqual(odd["ETag"], seven["ETag"])  # the defaults: last 7 days, daily

    def test_unknown_module_or_widget_is_404(self):
        self.assertEqual(self.client.get(reverse("admin:showcase_overview_fragment", args=("nope",))).status_code, 404)
        self.assertEqual(self.client.get(widget_url("nope")).status_code, 404)


class PermissionTests(fixtures.FreshCache, TestCase):
    def test_modules_need_their_permission(self):
        clerk = fixtures.staff("clerk@example.com", "showcase.view_payment")
        self.client.force_login(clerk)
        self.assertEqual(self.client.get(reverse("admin:showcase_overview")).status_code, 200)
        allowed = widget_url("gross_volume")
        refused = widget_url("subscriptions")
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

    def test_dismissing_hides_it_for_this_person_and_brings_the_next(self):
        key, following = guidance.RECOMMENDATIONS[0].key, guidance.RECOMMENDATIONS[1].key
        url = reverse("admin:showcase_dismiss_recommendation")
        self.assertEqual(self.client.get(url).status_code, 405)
        overview = self.client.get(reverse("admin:showcase_overview"))
        self.assertContains(overview, f'id="rec-{key}"')
        self.assertNotContains(overview, f'id="rec-{following}"')  # one at a time
        response = self.client.post(url, {"recommendation": key}, **HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'id="rec-{following}"')
        self.assertNotContains(self.client.get(reverse("admin:showcase_overview")), f'id="rec-{key}"')
        self.assertEqual(self.client.post(url, {"recommendation": "nope"}).status_code, 400)
