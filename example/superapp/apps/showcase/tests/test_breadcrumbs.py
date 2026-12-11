"""The showcase's breadcrumbs: Stripe's "Transactions" above a payment, a price under its product, the invoice's
sub-pages, the add page as one page, settings; crumbs the person may not open are words alone."""

import re
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ..models import Invoice, InvoiceLine
from . import fixtures

NAV = re.compile(r'<nav class="el-crumbs" aria-label="Breadcrumbs">(.*?)</nav>', re.S)
HEADER = re.compile(r'<header class="el-page-header[^"]*"|<header class="el-ed-top"')


def trail(html):
    """The crumbs a page draws: (words, href or None), outermost first."""
    found = NAV.search(html)
    if found is None:
        return []
    nav = re.sub(r"<svg.*?</svg>", "", found.group(1), flags=re.S)
    pairs = re.findall(r'(?:<a href="([^"]*)">|<span class="el-crumb-plain">)([^<]+)', nav)
    return [(words, href.replace("&amp;", "&") or None) for href, words in pairs]


class BreadcrumbTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.owner = fixtures.customer()
        self.paid = fixtures.payment(self.owner, "40.00", timezone.now() - timedelta(hours=1))
        self.plan = fixtures.price("29.00")

    def _page(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        html = response.content.decode()
        self.assertEqual(len(HEADER.findall(html)), 1, f"{url}: one page header")
        return html

    def test_a_payment_goes_back_to_transactions_as_the_person_left_them(self):
        url = reverse("admin:showcase_payment_change", args=(self.paid.pk,))
        html = self._page(f"{url}?_changelist_filters=view%3Dsucceeded%26q%3Dplan")
        transactions = reverse("admin:showcase_payment_changelist")
        self.assertEqual(trail(html), [("Transactions", f"{transactions}?view=succeeded&q=plan")])
        self.assertNotIn('class="el-eyebrow"', html)  # Stripe's dashboard dropped the uppercase "PAYMENT"

    def test_a_customer_goes_back_to_customers(self):
        html = self._page(reverse("admin:showcase_customer_change", args=(self.owner.pk,)))
        self.assertEqual(trail(html), [("Customers", reverse("admin:showcase_customer_changelist"))])

    def test_a_price_sits_under_its_product(self):
        html = self._page(reverse("admin:showcase_price_change", args=(self.plan.pk,)))
        self.assertEqual(trail(html), [
            ("Products", reverse("admin:showcase_product_changelist")),
            ("Starter", reverse("admin:showcase_product_change", args=(self.plan.product.pk,))),
        ])  # fmt: skip

    def test_the_trail_names_only_pages_the_person_may_open(self):
        self.client.force_login(fixtures.staff("clerk@example.com", "showcase.view_price"))
        html = self._page(reverse("admin:showcase_price_change", args=(self.plan.pk,)))
        self.assertEqual(trail(html), [("Products", None), ("Starter", None)])  # words, never a link

    def test_the_add_page_opened_as_a_page_has_one_header(self):
        html = self._page(reverse("admin:showcase_customer_add"))
        self.assertEqual(html.count('<h1 class="el-title"'), 1)
        self.assertEqual(trail(html), [("Customers", reverse("admin:showcase_customer_changelist"))])

    def test_an_invoices_pages_lead_back_to_it(self):
        draft = Invoice.objects.create(customer=self.owner)
        InvoiceLine.objects.create(invoice=draft, description="Plan", unit_amount=Decimal("10.00"))
        invoices = reverse("admin:showcase_invoice_changelist")
        record = reverse("admin:showcase_invoice_change", args=(draft.pk,))
        for name in ("showcase_invoice_editor", "showcase_invoice_history", "showcase_invoice_delete"):
            with self.subTest(page=name):
                html = self._page(reverse(f"admin:{name}", args=(draft.pk,)))
                self.assertEqual(trail(html), [("Invoices", invoices), ("Draft invoice", record)])

    def test_a_credit_note_and_a_wizard_lead_back_to_their_invoice(self):
        from ..services import invoices as service

        draft = Invoice.objects.create(customer=self.owner)
        InvoiceLine.objects.create(invoice=draft, description="Plan", unit_amount=Decimal("10.00"))
        invoice = service.finalize(draft.pk)
        expected = [("Invoices", reverse("admin:showcase_invoice_changelist")),
                    (invoice.number, reverse("admin:showcase_invoice_change", args=(invoice.pk,)))]  # fmt: skip
        for url in (reverse("admin:showcase_invoice_wizard", args=(invoice.pk, "status")),
                    reverse("admin:showcase_invoice_credit_note", args=(invoice.pk,))):  # fmt: skip
            with self.subTest(url=url):
                self.assertEqual(trail(self._page(url)), expected)

    def test_settings_pages_lead_back_to_settings(self):
        for name in ("settings_notifications", "settings_profile"):
            with self.subTest(page=name):
                self.assertEqual(trail(self._page(reverse(f"admin:{name}"))), [("Settings", reverse("admin:settings"))])

    def test_top_level_pages_have_none(self):
        for name in ("showcase_overview", "showcase_payment_changelist", "settings", "showcase_reports"):
            with self.subTest(page=name):
                self.assertEqual(trail(self._page(reverse(f"admin:{name}"))), [])
