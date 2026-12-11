"""The theme's name in what people see: the main pages, the fragments they load and the sign-in page never say
"Stripe" (the dashboard theme's former name and the pattern source quoted in its docs, never in the product)."""

import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import fixtures

FRAGMENT = re.compile(r'hx-get="([^"]+)"')


class NoStripeOnThePageTests(fixtures.FreshCache, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = fixtures.superuser()
        cls.customer = fixtures.customer()
        cls.payment = fixtures.payment(cls.customer, "20.00", timezone.now() - timedelta(hours=1))

    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def assert_no_stripe(self, url, **headers):
        response = self.client.get(url, **headers)
        self.assertEqual(response.status_code, 200, url)
        page = response.content.decode()
        self.assertIsNone(re.search("stripe", page, re.IGNORECASE), url)
        return page

    def test_the_main_pages_and_their_fragments(self):
        pages = [
            reverse("admin:index"),
            reverse("admin:showcase_overview"),
            reverse("admin:showcase_payment_changelist"),
            reverse("admin:showcase_payment_change", args=(self.payment.pk,)),
            reverse("admin:showcase_customer_changelist"),
            reverse("admin:showcase_customer_change", args=(self.customer.pk,)),
            reverse("admin:showcase_customer_add"),
            reverse("admin:showcase_invoice_changelist"),
            reverse("admin:ui_gallery"),
            reverse("admin:settings"),
            reverse("admin:settings_appearance"),
        ]
        for url in pages:
            with self.subTest(url=url):
                page = self.assert_no_stripe(url)
                for fragment in set(FRAGMENT.findall(page)):
                    if fragment.startswith("/"):
                        with self.subTest(fragment=fragment):
                            self.assert_no_stripe(fragment.replace("&amp;", "&"), HTTP_HX_REQUEST="true")

    def test_the_sign_in_page(self):
        self.client.logout()
        self.assert_no_stripe(reverse("admin:login"))
