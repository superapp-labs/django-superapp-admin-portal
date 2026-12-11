"""The showcase in the admin's drawers and dialogs (admin_portal ui/containers.py): a customer's sections, a product's
prices as summary rows, archiving a product that is in use."""

from __future__ import annotations

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ..models import Payment, Price, Product
from .fixtures import FreshCache, customer, price, subscription, superuser

DRAWER = {"HX-Request": "true", "X-UI-Container": "drawer"}
DIALOG = {"HX-Request": "true", "X-UI-Container": "dialog"}


class ShowcaseContainerTests(FreshCache, TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.client.force_login(superuser())

    def test_a_customers_rare_sections_are_collapsed(self) -> None:
        body = self.client.get(reverse("admin:showcase_customer_add"), headers=DRAWER).content.decode()
        self.assertIn("data-ui-title>Add customer</h2>", body)
        self.assertIn('<summary class="el-fdisc"><span>Billing information</span>', body)
        self.assertIn('<summary class="el-fdisc"><span>Metadata</span>', body)

    def test_a_section_pencil_edits_that_section(self) -> None:
        jane = customer()
        url = reverse("admin:showcase_customer_change", args=[jane.pk]) + "?_fieldset=billing-information"
        body = self.client.get(url, headers=DIALOG).content.decode()
        self.assertIn("data-ui-title>Edit billing information</h2>", body)
        self.assertIn('name="currency"', body)
        self.assertNotIn('name="email"', body)

    def test_a_products_prices_are_summary_rows_saved_with_it(self) -> None:
        plan = price("29.00")
        url = reverse("admin:showcase_product_change", args=[plan.product.pk]) + "?_edit=1"
        body = self.client.get(url, headers=DRAWER).content.decode()
        self.assertIn("Add another price", body)
        self.assertIn("data-inline-row", body)
        self.assertIn("29.00", body)

    def test_a_product_in_use_can_only_be_archived(self) -> None:
        plan = price("29.00")
        subscription(customer(), plan, timezone.now())
        url = reverse("admin:showcase_product_delete", args=[plan.product.pk])
        body = self.client.get(url, headers=DIALOG).content.decode()
        self.assertIn("Products that are in use can only be archived.", body)
        self.assertIn(reverse("admin:showcase_product_archive", args=[plan.product.pk]), body)
        self.assertNotIn("el-btn-danger", body)

    def test_archiving_a_product(self) -> None:
        product = Product.objects.create(name="Legacy")
        Price.objects.create(product=product, amount=Decimal("5.00"))
        url = reverse("admin:showcase_product_archive", args=[product.pk])
        self.assertIn("can&#x27;t be sold any more", self.client.get(url, headers=DIALOG).content.decode())
        self.assertEqual(self.client.post(url, headers=DIALOG).status_code, 204)
        product.refresh_from_db()
        self.assertFalse(product.active)

    def test_create_payment_is_the_admins_own_form_in_the_drawer(self) -> None:
        jane = customer()
        url = reverse("admin:showcase_payment_add")
        body = self.client.get(url, headers=DRAWER).content.decode()
        self.assertIn("data-ui-title>Create payment</h2>", body)
        self.assertIn('name="method"', body)
        self.assertEqual(self.client.post(url, {"method": "card"}, headers=DRAWER).status_code, 422)
        data = {"customer": jane.pk, "amount_0": "12.50", "amount_1": "EUR", "method": "card"}
        response = self.client.post(url, data, headers=DRAWER)
        made = Payment.objects.get(customer=jane)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["HX-Redirect"], reverse("admin:showcase_payment_change", args=[made.pk]))
