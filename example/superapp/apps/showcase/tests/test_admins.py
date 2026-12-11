import json
from datetime import timedelta
from decimal import Decimal

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from ..models import Invoice, InvoiceLine, Payment, PaymentStatus, Payout, Product
from . import fixtures

MODELS = ("payment", "customer", "invoice", "subscription", "payout", "product", "price")


def make_rows(n: int) -> None:
    """n of each record, with their relations."""
    now = timezone.now()
    for i in range(n):
        owner = fixtures.customer(f"Buyer {i}", email=f"buyer{i}@example.com")
        plan = fixtures.price(f"{10 + i}.00", name=f"Plan {i}")
        fixtures.payment(owner, "12.00", now - timedelta(hours=i))
        fixtures.subscription(owner, plan, now - timedelta(days=i))
        invoice = Invoice.objects.create(customer=owner)
        InvoiceLine.objects.create(invoice=invoice, description="Plan", unit_amount=Decimal("10.00"))
        Payout.objects.create(amount=Decimal("10.00"), arrival_date=timezone.localdate())


class AdminPagesTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())

    def test_every_list_record_and_add_page_renders(self):
        make_rows(2)
        for name in MODELS:
            changelist = self.client.get(reverse(f"admin:showcase_{name}_changelist"))
            self.assertEqual(changelist.status_code, 200, name)
            first = changelist.context["cl"].result_list[0]
            self.assertEqual(
                self.client.get(reverse(f"admin:showcase_{name}_change", args=(first.pk,))).status_code, 200, name
            )
            add = self.client.get(reverse(f"admin:showcase_{name}_add"))
            self.assertEqual(add.status_code, 403 if name == "payout" else 200, name)

    def test_lists_cost_the_same_queries_for_3_rows_as_for_12(self):
        def counts() -> dict[str, int]:
            found = {}
            for name in MODELS:
                url = reverse(f"admin:showcase_{name}_changelist")
                self.client.get(url)  # warm: what the shell keeps per process or session
                with CaptureQueriesContext(connection) as captured:
                    self.client.get(url)
                found[name] = len(captured)
            return found

        make_rows(3)
        few = counts()
        make_rows(9)
        self.assertEqual(counts(), few)

    def test_payments_list_has_its_view_tabs(self):
        make_rows(1)
        response = self.client.get(reverse("admin:showcase_payment_changelist"))
        for label in ("Succeeded", "Refunded", "Uncaptured", "Failed"):
            self.assertContains(response, label)
        self.assertContains(response, 'class="el-vtab')  # tabs without counts (Stripe), not count cards
        self.assertNotContains(response, 'class="el-ccard')


class PaymentActionTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.paid = fixtures.payment(fixtures.customer(), "40.00", timezone.now())

    def test_refund_asks_in_a_dialog_then_refunds(self):
        url = reverse("admin:showcase_payment_refund", args=(self.paid.pk,))
        dialog = self.client.get(url, headers={"X-UI-Container": "dialog"})
        self.assertContains(dialog, "Refund payment")
        self.assertContains(dialog, 'value="40.00"')  # all that is left, by default
        self.assertNotContains(dialog, "<html")
        response = self.client.post(url, {"amount": "15.00", "reason": "duplicate"}, headers={"HX-Request": "true"})
        self.assertEqual((response.status_code, json.loads(response["HX-Trigger"])), (204, {"ui:saved": {}}))
        self.paid.refresh_from_db()
        self.assertEqual((self.paid.status, self.paid.amount_refunded), (PaymentStatus.SUCCEEDED, Decimal("15.00")))
        self.client.post(url, {"amount": "25.00", "reason": "requested_by_customer"})
        self.paid.refresh_from_db()
        self.assertEqual(self.paid.status, PaymentStatus.REFUNDED)

    def test_a_refund_for_other_reasons_needs_a_note_and_never_more_than_is_left(self):
        url = reverse("admin:showcase_payment_refund", args=(self.paid.pk,))
        response = self.client.post(url, {"amount": "41.00", "reason": "other"})
        self.assertEqual(response.status_code, 422)
        self.assertContains(response, "Add a note to say why.", status_code=422)
        self.assertContains(response, "less than or equal to 40.00", status_code=422)
        self.paid.refresh_from_db()
        self.assertEqual(self.paid.amount_refunded, Decimal("0.00"))

    def test_from_a_list_row_a_refund_says_so_in_a_toast(self):
        url = reverse("admin:showcase_payment_refund", args=(self.paid.pk,))
        headers = {"HX-Request": "true", "HX-Current-URL": "http://testserver" + reverse("admin:showcase_payment_changelist")}
        response = self.client.post(url, {"amount": "40.00", "reason": "duplicate"}, headers=headers)
        self.assertEqual((response.status_code, response["HX-Reswap"]), (200, "none"))
        self.assertContains(response, "Payment refunded")

    def test_actions_follow_the_state(self):
        held = fixtures.payment(fixtures.customer(), "40.00", timezone.now(), status=PaymentStatus.UNCAPTURED)
        page = self.client.get(reverse("admin:showcase_payment_change", args=(held.pk,)))
        self.assertContains(page, "Capture payment")
        self.assertContains(page, "Cancel payment")
        self.assertNotContains(page, "Refund payment")
        page = self.client.get(reverse("admin:showcase_payment_change", args=(self.paid.pk,)))
        self.assertContains(page, "Refund payment")
        self.assertNotContains(page, "Capture payment")

    def test_cancel_an_uncaptured_payment(self):
        held = fixtures.payment(fixtures.customer(), "40.00", timezone.now(), status=PaymentStatus.UNCAPTURED)
        url = reverse("admin:showcase_payment_cancel", args=(held.pk,))
        self.client.post(url, {"reason": "abandoned"})
        held.refresh_from_db()
        self.assertEqual(held.status, PaymentStatus.CANCELED)
        page = self.client.get(reverse("admin:showcase_payment_change", args=(held.pk,)))
        self.assertContains(page, "Payment canceled")  # the timeline
        self.assertEqual(self.client.post(url, {"reason": "abandoned"}).status_code, 403)  # once only

    def test_create_payment_from_the_add_dialog(self):
        customer = self.paid.customer
        response = self.client.post(
            reverse("admin:showcase_payment_add"),
            {
                "customer": customer.pk,
                "amount_0": "15.50",
                "amount_1": "EUR",
                "method": "sepa",
                "description": "Phone order",
            },
        )
        self.assertEqual(response.status_code, 302)
        made = Payment.objects.get(description="Phone order")
        self.assertEqual(made.amount, Decimal("15.50"))
        self.assertEqual(made.status, PaymentStatus.SUCCEEDED)


class PricingPageTests(TestCase):
    def setUp(self):
        self.client.force_login(fixtures.superuser())

    def test_new_pricing_adds_a_product_and_its_price(self):
        url = reverse("admin:showcase_pricing")
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {
            "name": "Team plan", "description": "", "label_color": "#0055BC", "amount_0": "49.00", "amount_1": "EUR",
            "interval": "month", "active": "on",
        })  # fmt: skip
        product = Product.objects.get(name="Team plan")
        self.assertRedirects(response, reverse("admin:showcase_product_change", args=(product.pk,)))
        self.assertEqual(product.prices.get().amount, Decimal("49.00"))

    def test_a_taken_name_is_refused(self):
        Product.objects.create(name="Team plan")
        response = self.client.post(reverse("admin:showcase_pricing"), {
            "name": "team plan", "label_color": "#0055BC", "amount_0": "49.00", "amount_1": "EUR", "interval": "month",
        })  # fmt: skip
        self.assertContains(response, "exists already")


class ReportsPageTests(TestCase):
    def test_reports_page_renders_with_and_without_filters(self):
        self.client.force_login(fixtures.superuser())
        fixtures.payment(fixtures.customer(), "40.00", timezone.now())
        url = reverse("admin:showcase_reports")
        self.assertContains(self.client.get(url), "By period")
        today = timezone.localdate().isoformat()
        self.assertEqual(self.client.get(url, {"period_0": today, "period_1": today, "group": "week"}).status_code, 200)
