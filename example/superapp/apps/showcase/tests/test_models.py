from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from ..models import Invoice, Payment, PaymentMethod, PaymentStatus, Payout
from ..models.public_id import SUFFIX_LENGTH
from . import fixtures


class PublicIdTests(TestCase):
    def test_a_record_gets_a_stripe_like_id_when_first_saved(self):
        jane = fixtures.customer()
        paid = fixtures.payment(jane, "24.00", timezone.now())

        self.assertRegex(jane.public_id, rf"^cus_[A-Za-z0-9]{{{SUFFIX_LENGTH}}}$")
        self.assertTrue(paid.public_id.startswith("pi_"))
        kept = jane.public_id
        jane.save()
        self.assertEqual(jane.public_id, kept)


class StrTests(TestCase):
    def test_records_read_as_people_see_them(self):
        jane = fixtures.customer("Jane Diaz")
        plan = fixtures.price("29.00")
        paid = fixtures.payment(jane, "1234.50", timezone.now())
        payout = Payout.objects.create(amount=Decimal("10.00"), arrival_date=timezone.localdate())

        self.assertEqual(str(jane), "Jane Diaz")
        self.assertEqual(str(plan), "€29.00 / month")
        self.assertEqual(str(paid), f"€1,234.50 · {paid.public_id}")
        self.assertTrue(str(payout).startswith("€10.00 · po_"))


class PaymentRulesTests(TestCase):
    def test_a_failed_payment_says_why_and_only_cards_have_a_brand(self):
        jane = fixtures.customer()
        failed = Payment(
            customer=jane, amount=Decimal("5"), status=PaymentStatus.FAILED, method=PaymentMethod.SEPA, last4="4242"
        )
        with self.assertRaises(ValidationError) as caught:
            failed.full_clean()
        self.assertIn("failure_reason", caught.exception.message_dict)
        self.assertIn("card_brand", caught.exception.message_dict)

    def test_net_is_the_amount_less_fee_and_refund(self):
        paid = Payment(amount=Decimal("100.00"), fee=Decimal("1.75"), amount_refunded=Decimal("10.00"))
        self.assertEqual(paid.net, Decimal("88.25"))


class PriceTests(TestCase):
    def test_monthly_amount_spreads_a_yearly_price_over_twelve_months(self):
        self.assertEqual(fixtures.price("120.00", "year").monthly_amount, Decimal("10.00"))
        self.assertEqual(fixtures.price("500.00", "one_time", name="Setup").monthly_amount, Decimal("0.00"))


class InvoiceTests(TestCase):
    def test_numbers_count_up_from_finalised_invoices_and_overdue_means_open_past_its_due_date(self):
        jane = fixtures.customer()
        draft = Invoice.objects.create(customer=jane)
        first = Invoice.objects.create(customer=jane, status="open", due_date=timezone.localdate() - timedelta(days=1))
        second = Invoice.objects.create(customer=jane, status="paid")
        self.assertIsNone(draft.number)  # a draft gets its number when it is finalised
        self.assertEqual(first.number, "ACME-0001")
        self.assertEqual(second.number, "ACME-0002")
        self.assertFalse(draft.is_overdue)
        self.assertTrue(first.is_overdue)
        self.assertEqual(list(Invoice.objects.overdue()), [first])


class PaymentSettingsTests(TestCase):
    def test_the_defaults_pass_their_own_checks(self):
        from ..models import PaymentSettings

        PaymentSettings.load().full_clean()
