from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from superapp.apps.admin_portal.ui.dashboard import periods
from superapp.apps.admin_portal.ui.dashboard.periods import Window, local_midnight

from ..models import Currency, Invoice, InvoiceLine, InvoiceStatus, PaymentMethod, PaymentStatus, SubscriptionStatus
from ..services import dashboard, invoices, payments
from ..services.reports import payments_report
from . import fixtures

EUR = Currency.EUR


class MetricTests(fixtures.FreshCache, TestCase):
    """Three days (with the three before them to compare), a handful of payments: every metric by hand."""

    @classmethod
    def setUpTestData(cls):
        cls.day0 = local_midnight(timezone.localdate() - timedelta(days=10))
        day0 = cls.day0
        cls.window = Window(day0, day0 + timedelta(days=3), periods.DAY, day0 - timedelta(days=3), day0)
        jane = fixtures.customer("Jane Diaz", created=day0 + timedelta(hours=5))
        old = fixtures.customer("Old Timer", created=day0 - timedelta(days=40))
        fixtures.payment(jane, "100.00", day0 + timedelta(hours=1), fee=Decimal("2.00"))
        fixtures.payment(
            jane, "50.00", day0 + timedelta(days=1, hours=2), status=PaymentStatus.REFUNDED,
            fee=Decimal("1.00"), amount_refunded=Decimal("50.00"), method=PaymentMethod.PAYPAL,
        )  # fmt: skip
        fixtures.payment(
            old, "30.00", day0 + timedelta(days=2), status=PaymentStatus.FAILED, failure_reason="card_declined"
        )
        fixtures.payment(old, "80.00", day0 - timedelta(days=2))  # the compared period
        fixtures.payment(old, "999.00", day0 + timedelta(hours=3), currency=Currency.USD)  # another currency
        monthly, yearly = fixtures.price("29.00"), fixtures.price("120.00", "year", name="Growth")
        fixtures.subscription(old, monthly, day0 - timedelta(days=5))
        fixtures.subscription(
            old, yearly, day0 - timedelta(days=5), status=SubscriptionStatus.CANCELED,
            canceled_at=day0 + timedelta(days=1, hours=1),
        )  # fmt: skip

    def test_gross_volume_counts_captured_payments_in_the_default_currency(self):
        metric = dashboard.gross_volume(self.window, EUR)
        self.assertEqual([y for _x, y in metric.points], [Decimal("100.00"), Decimal("50.00"), 0])
        self.assertEqual(metric.value, Decimal("150.00"))
        self.assertEqual(metric.previous, Decimal("80.00"))
        self.assertAlmostEqual(metric.delta, 87.5)
        self.assertEqual(len(metric.compare_points), 3)

    def test_net_volume_takes_off_fees_and_refunds(self):
        self.assertEqual(dashboard.net_volume(self.window, EUR).value, Decimal("97.00"))

    def test_counts_and_average_order(self):
        self.assertEqual(dashboard.successful_payments(self.window, EUR).value, 2)
        self.assertEqual(dashboard.failed_payments(self.window, EUR).value, 1)
        average = dashboard.average_order(self.window, EUR)
        self.assertEqual(average.value, Decimal("75.00"))
        self.assertEqual(average.previous, Decimal("80.00"))

    def test_new_customers(self):
        metric = dashboard.new_customers(self.window, EUR)
        self.assertEqual(metric.value, 1)
        self.assertEqual(metric.previous, 0)

    def test_mrr_at_the_end_of_each_day_and_of_the_compared_period(self):
        metric = dashboard.mrr(self.window, EUR)
        # The yearly plan (10 a month) ran until an hour into the second day.
        self.assertEqual([y for _x, y in metric.points], [Decimal("39.00"), Decimal("29.00"), Decimal("29.00")])
        self.assertEqual(metric.value, Decimal("29.00"))
        self.assertEqual(metric.previous, Decimal("39.00"))

    def test_payment_methods_share_and_stacked_by_day(self):
        share = dict((key, value) for key, _label, value in dashboard.method_share(self.window, EUR).segments)
        self.assertEqual(share[PaymentMethod.CARD], Decimal("100.00"))
        self.assertEqual(share[PaymentMethod.PAYPAL], Decimal("50.00"))
        stacked = dashboard.payments_by_method(self.window, EUR)
        cards = next(values for key, _label, values in stacked.series if key == PaymentMethod.CARD)
        self.assertEqual(cards, [Decimal("100.00"), 0, 0])

    def test_subscription_statuses(self):
        counts = {key: n for key, _label, n in dashboard.subscription_statuses(EUR).segments}
        self.assertEqual(counts[SubscriptionStatus.ACTIVE], 1)
        self.assertEqual(counts[SubscriptionStatus.CANCELED], 1)

    def test_top_customers_by_what_they_paid_in_the_window(self):
        with self.assertNumQueries(1):
            top = dashboard.top_customers(self.window, EUR)
        self.assertEqual([(s.name, s.total) for s in top], [("Jane Diaz", Decimal("150.00"))])  # captured only

    def test_the_payments_breakdown_by_outcome(self):
        with self.assertNumQueries(1):
            share = dashboard.payment_breakdown(self.window, EUR)
        amounts = {key: value for key, _label, value in share.segments}
        self.assertEqual(
            amounts, {"succeeded": Decimal("100.00"), "uncaptured": 0, "refunded": Decimal("50.00"), "failed": Decimal("30.00")}
        )

    def test_failed_payments_with_how_many_there_are(self):
        with self.assertNumQueries(1):
            failed = dashboard.failed_payment_list(self.window)
        self.assertEqual([p.amount for p in failed], [Decimal("30.00")])
        self.assertEqual(failed.total, 1)
        with self.assertNumQueries(1):
            recent = dashboard.recent_payments(EUR, shown=2)
        self.assertEqual((len(recent), recent.total), (2, 5))

    def test_outstanding_invoices_by_days_overdue(self):
        today = timezone.localdate()
        jane = fixtures.customer("Ada Owes")
        for due, total in ((today + timedelta(days=3), "10.00"), (None, "5.00"), (today - timedelta(days=1), "20.00"),
                           (today - timedelta(days=45), "40.00"), (today - timedelta(days=200), "80.00")):  # fmt: skip
            invoice = Invoice.objects.create(customer=jane, status=InvoiceStatus.OPEN, due_date=due, currency=EUR)
            Invoice.objects.filter(pk=invoice.pk).update(total=Decimal(total))
        Invoice.objects.create(customer=jane, status=InvoiceStatus.PAID, due_date=today - timedelta(days=9))
        with self.assertNumQueries(1):
            aging = dashboard.outstanding_invoices(EUR, today)
        self.assertEqual(
            [(key, total, n) for key, _label, total, n in aging.buckets],
            [("not_due", Decimal("15.00"), 2), ("1_30", Decimal("20.00"), 1), ("31_60", Decimal("40.00"), 1),
             ("61_90", Decimal("0.00"), 0), ("91", Decimal("80.00"), 1)],
        )  # fmt: skip
        self.assertEqual((aging.total, aging.count), (Decimal("155.00"), 5))

    def test_payments_report_by_day(self):
        start = timezone.localtime(self.day0).date()
        report = payments_report(start, start + timedelta(days=2), periods.DAY, EUR)
        self.assertEqual(len(report.rows), 3)
        self.assertEqual(report.totals.gross, Decimal("150.00"))
        self.assertEqual(report.totals.refunded, Decimal("50.00"))
        self.assertEqual(report.totals.count, 2)


class TodayAndBalanceTests(fixtures.FreshCache, TestCase):
    def test_today_runs_up_hour_by_hour_against_yesterday(self):
        midnight = local_midnight(timezone.localdate())
        jane = fixtures.customer()
        for hours, amount in ((1, "10.00"), (11, "20.00"), (-23, "5.00"), (-11, "7.00")):
            fixtures.payment(jane, amount, midnight + timedelta(hours=hours))

        today = dashboard.today(EUR, now=midnight + timedelta(hours=12, minutes=30))

        self.assertEqual(today.total, Decimal("30.00"))
        self.assertEqual(today.yesterday_so_far, Decimal("5.00"))
        self.assertEqual(today.yesterday_total, Decimal("12.00"))
        self.assertEqual(len(today.points), 13)  # 00:00 … 12:00
        self.assertEqual(len(today.yesterday_points), 24)

    def test_balance_is_available_once_settled_and_incoming_before(self):
        jane = fixtures.customer()
        now = timezone.now()
        fixtures.payment(jane, "100.00", now - timedelta(days=3), fee=Decimal("2.00"))
        fixtures.payment(jane, "50.00", now - timedelta(hours=1), fee=Decimal("1.00"))
        balance = dashboard.balance(EUR, now=now)
        self.assertEqual(balance.available, Decimal("98.00"))
        self.assertEqual(balance.incoming, Decimal("49.00"))


class WindowTests(TestCase):
    def test_previous_period_lines_up_with_the_range(self):
        window = periods.window_for(periods.LAST_7_DAYS, periods.DAY, periods.PREVIOUS_PERIOD)
        self.assertEqual(len(window.buckets()), 7)
        self.assertEqual(len(window.compare_buckets()), 7)
        self.assertEqual(window.compare_end, window.start)

    def test_today_compares_with_yesterday_up_to_the_same_hour(self):
        window = periods.window_for(periods.TODAY, periods.HOUR, periods.PREVIOUS_PERIOD)
        self.assertEqual(window.start - window.compare_start, timedelta(days=1))
        self.assertEqual(window.end - window.compare_end, timedelta(days=1))


class PaymentServiceTests(TestCase):
    def test_refund_gives_the_whole_amount_back_once(self):
        paid = fixtures.payment(fixtures.customer(), "40.00", timezone.now())
        refunded = payments.refund(paid.pk)
        self.assertEqual(refunded.status, PaymentStatus.REFUNDED)
        self.assertEqual(refunded.amount_refunded, Decimal("40.00"))
        with self.assertRaises(ValidationError):
            payments.refund(paid.pk)

    def test_capture_only_uncaptured_payments(self):
        held = fixtures.payment(fixtures.customer(), "40.00", timezone.now(), status=PaymentStatus.UNCAPTURED)
        self.assertEqual(payments.capture(held.pk).status, PaymentStatus.SUCCEEDED)
        with self.assertRaises(ValidationError):
            payments.capture(held.pk)

    def test_create_payment_adds_its_fee(self):
        made = payments.create_payment(
            customer=fixtures.customer(), amount=Decimal("100.00"), currency=EUR, method=PaymentMethod.CARD
        )
        self.assertEqual(made.fee, Decimal("1.75"))
        self.assertEqual(made.status, PaymentStatus.SUCCEEDED)


class InvoiceServiceTests(TestCase):
    def test_send_opens_a_draft_with_a_due_date_and_void_closes_it(self):
        invoice = Invoice.objects.create(customer=fixtures.customer())
        with self.assertRaises(ValidationError):
            invoices.send(invoice.pk)  # no lines yet
        InvoiceLine.objects.create(invoice=invoice, description="Starter plan", quantity=2, unit_amount=Decimal("29"))
        invoices.recalculate_total(invoice)
        sent = invoices.send(invoice.pk)
        self.assertEqual(sent.status, InvoiceStatus.OPEN)
        self.assertIsNotNone(sent.due_date)
        self.assertEqual(Invoice.objects.get(pk=invoice.pk).total, Decimal("58.00"))
        self.assertEqual(invoices.void(invoice.pk).status, InvoiceStatus.VOID)
