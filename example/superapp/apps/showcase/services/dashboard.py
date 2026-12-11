"""The overview's numbers (DESIGN_SYSTEM.md §8 Overview): one aggregate query per module, returned as plain data
(dataclasses) that showcase/charts.py turns into charts. Amounts are in the account's default currency; payments in
other currencies are left out, as Stripe reports in one currency."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models import Window as Over
from django.db.models.functions import Coalesce, Trunc
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui.dashboard import Rows
from superapp.apps.admin_portal.ui.dashboard.periods import HOUR, Window, bucket_start, local_midnight, next_bucket

from ..models import (
    Customer,
    Interval,
    Invoice,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Payout,
    Subscription,
    SubscriptionStatus,
)
from ..models.money import ZERO
from ..models.payment import NET
from ..models.payout import UPCOMING
from ..models.subscription import EARNING

type Number = Decimal | int
type Points = list[tuple[datetime, Number]]

MONEY = DecimalField(max_digits=14, decimal_places=2)
SETTLING_DAYS = 2  # a payment reaches the available balance after this many days
RECENT_PAYMENTS = 5
TOP_CUSTOMERS = 5
# Outstanding invoices by how late they are: (label, fewest days overdue, most), None for no bound.
AGING = (
    ("not_due", _("Not yet due"), None, 0),
    ("1_30", _("1–30 days overdue"), 1, 30),
    ("31_60", _("31–60 days overdue"), 31, 60),
    ("61_90", _("61–90 days overdue"), 61, 90),
    ("91", _("Over 90 days overdue"), 91, None),
)


def _sum(expression: Any, **filters: Any) -> Coalesce:
    condition = Q(**filters) if filters else None
    return Coalesce(Sum(expression, filter=condition), Value(ZERO), output_field=MONEY)


# ---------------------------------------------------------------------------------------------------------------------
# Metric cards


@dataclass(frozen=True)
class Metric:
    """A metric card's numbers: the value over the window, the compared period's, and both as series."""

    key: str
    kind: str  # "money" or "count"
    currency: str
    value: Number
    previous: Number | None
    points: Points
    compare_points: Points = field(default_factory=list)

    @property
    def delta(self) -> float | None:
        """The change from the previous period in percent (None without one, or from zero)."""
        if self.previous in (None, 0):
            return None
        return float((Decimal(self.value) - Decimal(self.previous)) / Decimal(self.previous) * 100)


def _by_bucket(queryset: Any, window: Window, **aggregates: Any) -> dict[datetime, dict[str, Any]]:
    """One query: ``aggregates`` per bucket of the window and of the period it is compared with."""
    rows = (
        queryset.filter(window.created_q())
        .annotate(bucket=Trunc("created", window.interval))
        .values("bucket")
        .annotate(**aggregates)
        .order_by("bucket")
    )
    return {row["bucket"]: row for row in rows}


def _series(rows: dict[datetime, dict[str, Any]], window: Window, name: str) -> tuple[Points, Points]:
    """The current buckets' values of ``name``, and the compared period's at the same positions."""
    buckets = window.buckets()
    current = [(bucket, rows.get(bucket, {}).get(name) or 0) for bucket in buckets]
    compared = [
        (bucket, rows.get(then, {}).get(name) or 0)
        for bucket, then in zip(buckets, window.compare_buckets(), strict=False)
    ]
    return current, compared


def _summed(key: str, kind: str, currency: str, window: Window, current: Points, compared: Points) -> Metric:
    return Metric(
        key=key,
        kind=kind,
        currency=currency,
        value=sum(y for _x, y in current),
        previous=sum(y for _x, y in compared) if window.compared else None,
        points=current,
        compare_points=compared,
    )


def _payments(currency: str) -> Any:
    return Payment.objects.in_currency(currency)


def gross_volume(window: Window, currency: str) -> Metric:
    rows = _by_bucket(_payments(currency).captured(), window, total=_sum("amount"))
    return _summed("gross_volume", "money", currency, window, *_series(rows, window, "total"))


def net_volume(window: Window, currency: str) -> Metric:
    rows = _by_bucket(_payments(currency).captured(), window, total=_sum(NET))
    return _summed("net_volume", "money", currency, window, *_series(rows, window, "total"))


def successful_payments(window: Window, currency: str) -> Metric:
    rows = _by_bucket(_payments(currency).captured(), window, n=Count("pk"))
    return _summed("successful_payments", "count", currency, window, *_series(rows, window, "n"))


def failed_payments(window: Window, currency: str) -> Metric:
    rows = _by_bucket(_payments(currency).filter(status=PaymentStatus.FAILED), window, n=Count("pk"))
    return _summed("failed_payments", "count", currency, window, *_series(rows, window, "n"))


def average_order(window: Window, currency: str) -> Metric:
    """Gross volume per successful payment, per bucket and over the window."""
    rows = _by_bucket(_payments(currency).captured(), window, total=_sum("amount"), n=Count("pk"))
    totals, compared_totals = _series(rows, window, "total")
    counts, compared_counts = _series(rows, window, "n")

    def average(total: Number, n: Number) -> Decimal:
        return (Decimal(total) / n).quantize(Decimal("0.01")) if n else ZERO

    points = [(x, average(t, n)) for (x, t), (_x, n) in zip(totals, counts, strict=True)]
    compare_points = [(x, average(t, n)) for (x, t), (_x, n) in zip(compared_totals, compared_counts, strict=True)]
    value = average(sum(t for _x, t in totals), sum(n for _x, n in counts))
    previous = None
    if window.compared:
        previous = average(sum(t for _x, t in compared_totals), sum(n for _x, n in compared_counts))
    return Metric("average_order", "money", currency, value, previous, points, compare_points)


def new_customers(window: Window, currency: str) -> Metric:
    rows = _by_bucket(Customer.objects.all(), window, n=Count("pk"))
    return _summed("new_customers", "count", currency, window, *_series(rows, window, "n"))


def mrr(window: Window, currency: str) -> Metric:
    """Monthly recurring revenue at the end of each bucket: the subscriptions earning then (one query: their start,
    end and monthly amount)."""
    rows = list(
        Subscription.objects.filter(price__currency=currency, price__interval__in=(Interval.MONTH, Interval.YEAR))
        .filter(Q(status__in=EARNING) | Q(status=SubscriptionStatus.CANCELED))
        .values_list("created", "canceled_at", "price__amount", "price__interval")
    )
    monthly = [
        (created, canceled, amount if interval == Interval.MONTH else (amount / 12))
        for created, canceled, amount, interval in rows
    ]

    def at(moment: datetime) -> Decimal:
        total = sum(
            (
                amount
                for created, canceled, amount in monthly
                if created < moment and (canceled is None or canceled >= moment)
            ),
            start=ZERO,
        )
        return total.quantize(Decimal("0.01"))

    now = timezone.now()
    ends = [min(_bucket_end(window, bucket), now) for bucket in window.buckets()]
    points = [(bucket, at(end)) for bucket, end in zip(window.buckets(), ends, strict=True)]
    compare_points = [
        (bucket, at(_bucket_end(window, then)))
        for bucket, then in zip(window.buckets(), window.compare_buckets(), strict=False)
    ]
    value = points[-1][1] if points else ZERO
    previous = at(min(window.compare_end, now)) if window.compared else None
    return Metric("mrr", "money", currency, value, previous, points, compare_points)


def _bucket_end(window: Window, bucket: datetime) -> datetime:
    return next_bucket(bucket, window.interval)


@dataclass(frozen=True)
class MetricSpec:
    key: str
    title: Any
    info: Any
    compute: Callable[[Window, str], Metric]
    permission: str
    list_url: str  # the admin list behind the card ("View more")


METRICS: dict[str, MetricSpec] = {
    spec.key: spec
    for spec in (
        MetricSpec(
            "gross_volume", _("Gross volume"), _("All captured payments, before refunds and fees."),
            gross_volume, "showcase.view_payment", "admin:showcase_payment_changelist",
        ),
        MetricSpec(
            "net_volume", _("Net volume"), _("Gross volume less refunds and processing fees."),
            net_volume, "showcase.view_payment", "admin:showcase_payment_changelist",
        ),
        MetricSpec(
            "new_customers", _("New customers"), _("Customers added in the period."),
            new_customers, "showcase.view_customer", "admin:showcase_customer_changelist",
        ),
        MetricSpec(
            "successful_payments", _("Successful payments"), _("Payments that were captured."),
            successful_payments, "showcase.view_payment", "admin:showcase_payment_changelist",
        ),
        MetricSpec(
            "failed_payments", _("Failed payments"), _("Payments the bank or card network declined."),
            failed_payments, "showcase.view_payment", "admin:showcase_payment_changelist",
        ),
        MetricSpec(
            "average_order", _("Average order"), _("Gross volume divided by successful payments."),
            average_order, "showcase.view_payment", "admin:showcase_payment_changelist",
        ),
        MetricSpec(
            "mrr", _("MRR"), _("Monthly recurring revenue of active and past due subscriptions."),
            mrr, "showcase.view_subscription", "admin:showcase_subscription_changelist",
        ),
    )
}  # fmt: skip


# ---------------------------------------------------------------------------------------------------------------------
# Today


@dataclass(frozen=True)
class Today:
    """Gross volume today, hour by hour (running total), next to yesterday's."""

    currency: str
    total: Decimal
    yesterday_so_far: Decimal
    yesterday_total: Decimal
    points: Points
    yesterday_points: Points
    as_of: datetime


def today(currency: str, now: datetime | None = None) -> Today:
    now = timezone.localtime(now or timezone.now())
    midnight = local_midnight(now.date())
    yesterday = midnight - timedelta(days=1)
    rows = dict(
        _payments(currency)
        .captured()
        .filter(created__gte=yesterday, created__lt=midnight + timedelta(days=1))
        .annotate(bucket=Trunc("created", HOUR))
        .values("bucket")
        .annotate(total=_sum("amount"))
        .values_list("bucket", "total")
    )
    hours = [midnight + timedelta(hours=n) for n in range(24)]
    current_hour = bucket_start(now, HOUR)
    points, yesterday_points, running, running_yesterday = [], [], ZERO, ZERO
    yesterday_so_far = ZERO
    for hour in hours:
        running_yesterday += rows.get(hour - timedelta(days=1), ZERO)
        yesterday_points.append((hour, running_yesterday))
        if hour <= current_hour:
            running += rows.get(hour, ZERO)
            points.append((hour, running))
            yesterday_so_far = running_yesterday
    return Today(currency, running, yesterday_so_far, running_yesterday, points, yesterday_points, now)


# ---------------------------------------------------------------------------------------------------------------------
# Balance and payouts


@dataclass(frozen=True)
class Balance:
    currency: str
    available: Decimal
    incoming: Decimal

    @property
    def total(self) -> Decimal:
        return self.available + self.incoming


def balance(currency: str, now: datetime | None = None) -> Balance:
    """What is not paid out yet: available once it settled, incoming before (one query)."""
    settled = (now or timezone.now()) - timedelta(days=SETTLING_DAYS)
    numbers = (
        _payments(currency)
        .captured()
        .filter(payout__isnull=True)
        .aggregate(available=_sum(NET, created__lt=settled), incoming=_sum(NET, created__gte=settled))
    )
    return Balance(currency, numbers["available"], numbers["incoming"])


@dataclass(frozen=True)
class Payouts:
    upcoming: list[Payout]
    recent: list[Payout]

    @property
    def next(self) -> Payout | None:
        return self.upcoming[0] if self.upcoming else None


def payouts(currency: str, shown: int = 3) -> Payouts:
    """The payouts on their way and the last ones paid (one query)."""
    found = list(Payout.objects.filter(currency=currency).order_by("-arrival_date", "-created")[: shown * 2])
    upcoming = sorted((p for p in found if p.status in UPCOMING), key=lambda p: p.arrival_date)
    recent = [p for p in found if p.status not in UPCOMING][:shown]
    return Payouts(upcoming[:shown], recent)


# ---------------------------------------------------------------------------------------------------------------------
# Charts of the period


@dataclass(frozen=True)
class Stacked:
    """Values per bucket and per series (a stacked bar chart)."""

    currency: str
    buckets: list[datetime]
    series: list[tuple[str, Any, list[Number]]]  # (key, label, one value per bucket)


def payments_by_method(window: Window, currency: str) -> Stacked:
    """Gross volume per payment method and bucket (one query)."""
    rows = (
        _payments(currency)
        .captured()
        .filter(created__gte=window.start, created__lt=window.end)
        .annotate(bucket=Trunc("created", window.interval))
        .values("bucket", "method")
        .annotate(total=_sum("amount"))
        .order_by()
    )
    found = {(row["bucket"], row["method"]): row["total"] for row in rows}
    buckets = window.buckets()
    series = [
        (method.value, method.label, [found.get((bucket, method.value), ZERO) for bucket in buckets])
        for method in PaymentMethod
    ]
    return Stacked(currency, buckets, series)


@dataclass(frozen=True)
class Share:
    """Parts of a whole (a meter or a donut)."""

    currency: str
    segments: list[tuple[str, Any, Number]]  # (key, label, value)

    @property
    def total(self) -> Number:
        return sum((value for _key, _label, value in self.segments), start=0)


def method_share(window: Window, currency: str) -> Share:
    """Gross volume per payment method over the window (one query)."""
    rows = dict(
        _payments(currency)
        .captured()
        .filter(created__gte=window.start, created__lt=window.end)
        .values("method")
        .annotate(total=_sum("amount"))
        .order_by()
        .values_list("method", "total")
    )
    return Share(currency, [(m.value, m.label, rows.get(m.value, ZERO)) for m in PaymentMethod])


def subscription_statuses(currency: str) -> Share:
    """Subscriptions by status today (one query)."""
    rows = dict(Subscription.objects.values("status").annotate(n=Count("pk")).order_by().values_list("status", "n"))
    return Share(currency, [(s.value, s.label, rows.get(s.value, 0)) for s in SubscriptionStatus])


def _rows(queryset: Any, shown: int) -> Rows:
    """The first ``shown`` rows and how many there are in all, in one query (a window count over the whole set)."""
    rows = list(queryset.annotate(in_all=Over(Count("pk")))[:shown])
    return Rows(rows, rows[0].in_all if rows else 0)


def recent_payments(currency: str, shown: int = RECENT_PAYMENTS) -> Rows:
    """The latest payments with their customers, and how many there are (one query)."""
    return _rows(Payment.objects.select_related("customer").order_by("-created"), shown)


def failed_payment_list(window: Window, shown: int = RECENT_PAYMENTS) -> Rows:
    """The latest failed payments in the window with their customers, and how many failed in it (one query)."""
    failed = Payment.objects.filter(status=PaymentStatus.FAILED, created__gte=window.start, created__lt=window.end)
    return _rows(failed.select_related("customer").order_by("-created"), shown)


# The payments breakdown: (status key, its label) in the order the bar and its legend draw them.
BREAKDOWN = (
    ("succeeded", _("Succeeded")),
    ("uncaptured", _("Uncaptured")),
    ("refunded", _("Refunded")),
    ("failed", _("Failed")),
)


def payment_breakdown(window: Window, currency: str) -> Share:
    """What the window's payments came to: succeeded, uncaptured, refunded and failed amounts (one query)."""
    in_window = _payments(currency).filter(created__gte=window.start, created__lt=window.end)
    sums = in_window.aggregate(
        succeeded=_sum("amount", status=PaymentStatus.SUCCEEDED),
        uncaptured=_sum("amount", status=PaymentStatus.UNCAPTURED),
        refunded=_sum("amount_refunded"),
        failed=_sum("amount", status=PaymentStatus.FAILED),
    )
    return Share(currency, [(key, label, sums[key]) for key, label in BREAKDOWN])


@dataclass(frozen=True)
class Spender:
    """A customer and what they paid in the window."""

    pk: int
    name: str
    email: str
    total: Decimal
    currency: str


def top_customers(window: Window, currency: str, shown: int = TOP_CUSTOMERS) -> list[Spender]:
    """The customers who paid the most in the window (one query)."""
    rows = (
        _payments(currency)
        .captured()
        .filter(created__gte=window.start, created__lt=window.end)
        .values("customer_id", "customer__name", "customer__email")
        .annotate(total=_sum("amount"))
        .order_by("-total", "customer_id")[:shown]
    )
    return [
        Spender(row["customer_id"], row["customer__name"], row["customer__email"], row["total"], currency)
        for row in rows
    ]


@dataclass(frozen=True)
class Aging:
    """Open invoices by how late they are: (key, label, total, count) per bucket."""

    currency: str
    buckets: list[tuple[str, Any, Decimal, int]]

    @property
    def total(self) -> Decimal:
        return sum((total for _key, _label, total, _n in self.buckets), start=ZERO)

    @property
    def count(self) -> int:
        return sum(n for _key, _label, _total, n in self.buckets)


def _overdue(today: date, fewest: int | None, most: int | None) -> Q:
    """Invoices ``fewest`` to ``most`` days overdue today (None: no bound); not yet due also takes those without a due
    date."""
    if fewest is None:
        return Q(due_date__gte=today) | Q(due_date__isnull=True)
    q = Q(due_date__lte=today - timedelta(days=fewest))
    if most is not None:
        q &= Q(due_date__gte=today - timedelta(days=most))
    return q


def outstanding_invoices(currency: str, today: date | None = None) -> Aging:
    """Open invoices in the currency by days overdue today (one query: a sum and a count per bucket)."""
    today = today or timezone.localdate()
    aggregates: dict[str, Any] = {}
    for key, _label, fewest, most in AGING:
        q = _overdue(today, fewest, most)
        aggregates[f"{key}_total"] = Coalesce(Sum("total", filter=q), Value(ZERO), output_field=MONEY)
        aggregates[f"{key}_n"] = Count("pk", filter=q)
    found = Invoice.objects.filter(status=InvoiceStatus.OPEN, currency=currency).aggregate(**aggregates)
    return Aging(currency, [(key, label, found[f"{key}_total"], found[f"{key}_n"]) for key, label, _f, _m in AGING])
