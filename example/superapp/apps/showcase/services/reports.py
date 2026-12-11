"""The payments report: gross, refunds, fees, net and counts per day, week or month (one aggregate query)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, Q
from django.db.models.functions import Trunc

from superapp.apps.admin_portal.ui.dashboard.periods import Window, local_midnight

from ..models import Payment
from ..models.payment import NET
from .dashboard import _sum


@dataclass(frozen=True)
class ReportRow:
    bucket: datetime
    gross: Decimal
    refunded: Decimal
    fees: Decimal
    net: Decimal
    count: int


@dataclass(frozen=True)
class Report:
    currency: str
    rows: list[ReportRow]

    @property
    def totals(self) -> ReportRow | None:
        if not self.rows:
            return None
        return ReportRow(
            self.rows[0].bucket,
            sum((r.gross for r in self.rows), Decimal(0)),
            sum((r.refunded for r in self.rows), Decimal(0)),
            sum((r.fees for r in self.rows), Decimal(0)),
            sum((r.net for r in self.rows), Decimal(0)),
            sum(r.count for r in self.rows),
        )


def payments_report(start: date, end: date, group: str, currency: str, customer: str = "") -> Report:
    window = Window(local_midnight(start), local_midnight(end + timedelta(days=1)), group)
    payments = Payment.objects.in_currency(currency).captured().between(window.start, window.end)
    if customer:
        payments = payments.filter(Q(customer__email__icontains=customer) | Q(customer__name__icontains=customer))
    found = {
        row["bucket"]: row
        for row in payments.annotate(bucket=Trunc("created", group))
        .values("bucket")
        .annotate(
            gross=_sum("amount"), refunded=_sum("amount_refunded"), fees=_sum("fee"), net=_sum(NET), n=Count("pk")
        )
        .order_by("bucket")
    }
    zero = Decimal("0.00")
    rows = []
    for bucket in window.buckets():
        row = found.get(bucket, {})
        rows.append(
            ReportRow(
                bucket, row.get("gross", zero), row.get("refunded", zero), row.get("fees", zero), row.get("net", zero),
                row.get("n", 0),
            )
        )  # fmt: skip
    return Report(currency, rows)
