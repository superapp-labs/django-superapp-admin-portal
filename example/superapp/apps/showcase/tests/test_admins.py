import json
from datetime import timedelta
from decimal import Decimal

from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from ..models import Invoice, InvoiceLine, Payment, PaymentSettings, PaymentStatus, Payout, Price, Product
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

    def test_payments_list_has_stripes_transaction_columns(self):
        make_rows(1)
        response = self.client.get(reverse("admin:showcase_payment_changelist"))
        head = response.content.decode().split("<thead>")[1].split("</thead>")[0]
        shown = ("Amount", "Status", "Payment method", "Description", "Customer name", "Customer email", "Date",
                 "Fee", "Net", "Payment ID")  # fmt: skip
        for label in shown:
            self.assertIn(label, head)
        for hidden in ("Refunded", "Statement descriptor"):  # until the person shows them (Table settings)
            self.assertNotIn(hidden, head)
        self.assertContains(response, 'class="el-dt-clip is-email">buyer0@example.com</span>')

    def test_amounts_are_right_aligned_in_every_list(self):
        make_rows(1)
        for name, column in (("customer", "spend_cell"), ("subscription", "price_cell"), ("payout", "amount_cell")):
            body = self.client.get(reverse(f"admin:showcase_{name}_changelist")).content.decode()
            self.assertRegex(body, rf'<th scope="col" class="column-{column} el-dt-\w+ is-num', name)

    def test_transactions_are_payments_and_payouts_as_tabs(self):
        make_rows(1)
        payments = self.client.get(reverse("admin:showcase_payment_changelist")).content.decode()
        payouts = self.client.get(reverse("admin:showcase_payout_changelist")).content.decode()
        for body, current in ((payments, "Payments"), (payouts, "Payouts")):
            self.assertIn('data-guide="page-title">Transactions</h1>', body)
            self.assertIn(f'aria-current="page">{current}</a>', body.split('class="el-stabs"')[1].split("</nav>")[0])
        self.assertIn("Create subscription", payments)  # Stripe's tip above its payments
        self.assertNotIn("Create subscription", payouts)
        # Shown from the first paint: x-show would keep it hidden until Alpine starts, then push the table down.
        notice = payments.split('id="ui-callout"')[1].split(">")[0]
        self.assertIn('x-bind:hidden="!shown"', notice)
        self.assertNotIn("x-show", notice)

    def test_a_sidebar_group_is_drawn_as_the_person_left_it(self):
        def catalogue(name):
            body = self.client.get(reverse(name)).content.decode()
            return body.split('data-tree="product-catalogue"')[0].rsplit("<div", 1)[1]

        self.assertIn('class="el-nav-tree open current"', catalogue("admin:showcase_product_changelist"))
        self.assertIn('class="el-nav-tree"', catalogue("admin:showcase_customer_changelist"))
        self.client.cookies["ui_nav_open"] = "product-catalogue"  # shell.js: it was open on screen
        self.assertIn('class="el-nav-tree open"', catalogue("admin:showcase_customer_changelist"))

    def test_the_sidebar_says_transactions_on_both_tabs(self):
        from django.test import RequestFactory

        from ..sidebar import in_transactions, on_overview

        factory = RequestFactory()
        for name in ("payment", "payout"):
            self.assertTrue(in_transactions(factory.get(reverse(f"admin:showcase_{name}_changelist"))))
        self.assertFalse(in_transactions(factory.get(reverse("admin:showcase_customer_changelist"))))
        self.assertTrue(on_overview(factory.get(reverse("admin:showcase_overview"))))
        self.assertFalse(on_overview(factory.get(reverse("admin:showcase_payment_changelist"))))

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
        def labels(payment):
            response = self.client.get(reverse("admin:showcase_payment_change", args=(payment.pk,)))
            return [action.label for action in response.context["ui_header_actions"].buttons]

        held = fixtures.payment(fixtures.customer(), "40.00", timezone.now(), status=PaymentStatus.UNCAPTURED)
        self.assertEqual(labels(held), ["Capture payment", "Cancel payment"])
        self.assertEqual(labels(self.paid), ["Refund"])  # "Edit payment" waits in "More actions", as on Stripe

    def test_the_page_reads_as_stripes_payment(self):
        self.client.post(reverse("admin:showcase_payment_refund", args=(self.paid.pk,)), {"amount": "5.00",
                         "reason": "duplicate"})  # fmt: skip
        response = self.client.get(reverse("admin:showcase_payment_change", args=(self.paid.pk,)))
        html = response.content.decode()
        transactions = reverse("admin:showcase_payment_changelist")
        crumbs = html.split('aria-label="Breadcrumbs"')[1].split("</nav>")[0]
        self.assertIn(f'<a href="{transactions}">', crumbs)  # the breadcrumb: its section, back to its list
        self.assertIn("Transactions</a>", crumbs)
        self.assertNotContains(response, 'class="el-eyebrow"')
        self.assertContains(response, '<h2 id="ui-activity-title">Timeline</h2>')
        self.assertContains(response, "Add note")
        breakdown = html.split('id="ui-breakdown-title"')[1].split("</section>")[0]
        for words in ("Payment amount", "€40.00 EUR", "Processing fees", "Refunded amount", "−€5.00 EUR",
                      "Net amount"):  # fmt: skip
            self.assertIn(words, breakdown)
        self.assertNotIn('id="ui-fieldset-1"', html)  # the raw fieldsets are in the edit form only
        self.assertContains(response, reverse("admin:showcase_payment_field", args=(self.paid.pk, "description")))
        rail = html.split('aria-label="Summary"')[1]
        for words in ("Payment ID", "Statement descriptor", "Risk evaluation", "Source", "Customer"):
            self.assertIn(words, rail)

    def test_the_description_has_its_own_dialog(self):
        url = reverse("admin:showcase_payment_field", args=(self.paid.pk, "description"))
        dialog = self.client.get(url, headers={"X-UI-Container": "dialog"})
        self.assertContains(dialog, "Edit description")
        self.assertContains(dialog, 'name="description"')
        response = self.client.post(url, {"description": "Admin fee"}, headers={"HX-Request": "true"})
        self.assertEqual(response.status_code, 204)
        self.paid.refresh_from_db()
        self.assertEqual(self.paid.description, "Admin fee")
        self.assertEqual(self.client.get(reverse("admin:showcase_payment_field", args=(self.paid.pk, "fee"))).status_code,
                         404)  # read-only there  # fmt: skip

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


class ArchiveOnlyTests(TestCase):
    def test_delete_selected_keeps_a_product_with_prices(self):
        """A product in use can only be archived (ui_archive_field), also from the list's "Delete selected"."""
        self.client.force_login(fixtures.superuser())
        plan = fixtures.price()
        chosen = {"action": "delete_selected", ACTION_CHECKBOX_NAME: [plan.product.pk], "post": "yes"}
        response = self.client.post(reverse("admin:showcase_product_changelist"), chosen)
        self.assertContains(response, "Products that are in use can only be archived.")
        self.assertTrue(Price.objects.filter(pk=plan.pk, product=plan.product).exists())


class ExportSecretTests(TestCase):
    def test_the_webhook_signing_secret_is_never_exported(self):
        """PaymentSettings names it a secret (secret_fields); an admin of it that doesn't still leaves it out."""
        from django.test import RequestFactory
        from unfold.sites import UnfoldAdminSite

        from superapp.apps.admin_portal.admin import SuperAppModelAdmin

        settings = PaymentSettings.load()
        settings.webhook_signing_secret = "whsec_do-not-leak"
        settings.save()
        request = RequestFactory().get("/")
        request.user = fixtures.superuser()
        model_admin = SuperAppModelAdmin(PaymentSettings, UnfoldAdminSite(name="payment_settings_test"))
        resource = model_admin.get_export_resource_classes(request)[0]()
        exported = resource.export(PaymentSettings.objects.filter(pk=settings.pk))
        self.assertIn("statement_descriptor", exported.headers)
        self.assertNotIn("webhook_signing_secret", exported.headers)
        self.assertNotIn("whsec_do-not-leak", exported.csv)


class ReportsPageTests(TestCase):
    def test_reports_page_renders_with_and_without_filters(self):
        self.client.force_login(fixtures.superuser())
        fixtures.payment(fixtures.customer(), "40.00", timezone.now())
        url = reverse("admin:showcase_reports")
        self.assertContains(self.client.get(url), "By period")
        today = timezone.localdate().isoformat()
        self.assertEqual(self.client.get(url, {"period_0": today, "period_1": today, "group": "week"}).status_code, 200)


class PolishTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())

    def test_a_products_rail_has_one_details(self):
        product = Product.objects.create(name="Team plan")
        html = self.client.get(reverse("admin:showcase_product_change", args=(product.pk,))).content.decode()
        rail = html.split('aria-label="Summary"')[1]
        self.assertEqual(rail.count(">Details</h2>"), 1)
        self.assertIn(product.public_id, rail)

    def test_dates_read_as_the_themes(self):
        from ..services.dates import short_datetime

        moment = timezone.make_aware(timezone.datetime(timezone.localdate().year, 12, 10, 23, 59))
        self.assertEqual(short_datetime(moment), "10 Dec, 23:59")


class RecordPagesTests(fixtures.FreshCache, TestCase):
    """Every showcase record page says each thing once, in the right words: the public ID, money with its
    currency, one "Details", related records as the standard tables."""

    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.owner = fixtures.customer()
        self.payout = Payout.objects.create(amount=Decimal("13672.76"), arrival_date=timezone.localdate(),
                                            status="paid")  # fmt: skip
        for index in range(7):
            fixtures.payment(self.owner, "100.00", timezone.now() - timedelta(hours=index), payout=self.payout,
                             fee=Decimal("2.00"))  # fmt: skip

    def _page(self, name, pk):
        response = self.client.get(reverse(f"admin:showcase_{name}_change", args=(pk,)))
        self.assertEqual(response.status_code, 200, name)
        return response, response.content.decode()

    def test_a_payout_reads_as_stripes(self):
        response, html = self._page("payout", self.payout.pk)
        crumbs = html.split('aria-label="Breadcrumbs"')[1].split("</nav>")[0]
        self.assertIn(f'<a href="{reverse("admin:showcase_payout_changelist")}">', crumbs)
        self.assertIn("Transactions</a>", crumbs)
        self.assertIn('€13,672.76 <span class="el-title-unit">EUR</span>', html)
        self.assertEqual([str(f.label) for f in response.context["ui_key_facts"]],
                         ["Arrival date", "Bank account", "Method", "Type"])  # fmt: skip
        breakdown = html.split('id="ui-breakdown-title"')[1].split("</section>")[0]
        for words in ("7 payments", "€700.00 EUR", "Fees", "−€14.00 EUR", "Payout amount", "€13,672.76 EUR"):
            self.assertIn(words, breakdown)
        table = next(m for m in response.context["ui_table_modules"] if m.key.startswith("related"))
        self.assertEqual((len(table.rows), table.count, table.add), (5, 7, ""))
        self.assertNotIn("13672.76", html)
        self.assertEqual(response.context["ui_header_actions"].buttons, [])  # nothing to edit in the header
        rail = html.split('aria-label="Summary"')[1]
        self.assertEqual(rail.count(">Details</h2>"), 1)
        self.assertIn(self.payout.public_id, rail)

    def test_no_record_page_shows_a_primary_key_or_two_details(self):
        plan = fixtures.price("29.00")
        held = fixtures.subscription(self.owner, plan, timezone.now())
        for name, obj in (("price", plan), ("subscription", held), ("product", plan.product),
                          ("customer", self.owner), ("payout", self.payout)):  # fmt: skip
            with self.subTest(name=name):
                response, html = self._page(name, obj.pk)
                rail = html.split('aria-label="Summary"')[1]
                self.assertLessEqual(rail.count(">Details</h2>"), 1)
                ids = [row.value for row in response.context["ui_details_rows"] if str(row.label).endswith("ID")]
                self.assertNotIn(str(obj.pk), [str(value) for value in ids])

    def test_money_reads_with_its_currency(self):
        plan = fixtures.price("29.00")
        _response, html = self._page("price", plan.pk)
        self.assertIn("€29.00 EUR", html.split('id="ui-detail"')[1])
        _response, html = self._page("product", plan.product.pk)
        prices = html.split(">Prices</h2>")[1].split("</section>")[0]
        self.assertIn("€29.00 EUR", prices)
        self.assertNotIn(">29.00<", prices)
        _response, html = self._page("customer", self.owner.pk)
        self.assertIn("€0.00 EUR", html.split('aria-label="Summary"')[1])  # the balance
        strip = html.split('class="el-keyfacts"')[1].split("</dl>")[0]
        self.assertIn(f'data-copy="{self.owner.public_id}"', strip)  # the ID, copied from the strip

    def test_the_status_is_the_badge_not_a_row_again(self):
        plan = fixtures.price("29.00")
        held = fixtures.subscription(self.owner, plan, timezone.now())
        for name, obj in (("subscription", held), ("price", plan), ("product", plan.product)):
            with self.subTest(name=name):
                response, _html = self._page(name, obj.pk)
                labels = [str(row.label) for m in response.context["ui_main_modules"] for row in m.rows]
                self.assertTrue(labels)
                self.assertFalse({"Status", "Active"} & set(labels), labels)
                self.assertTrue(response.context["ui_detail_badge"])
