"""The sidebar's badges (settings.py "count"): one indexed count each, run on every admin page."""

from __future__ import annotations

from django.http import HttpRequest
from django.urls import reverse

from .models import Invoice, Payment


def payments_needing_attention(request: HttpRequest) -> int:
    """Disputed and uncaptured payments: someone has to act on them."""
    return Payment.objects.needs_attention().count()


def on_overview(request: HttpRequest) -> bool:
    """"Overview" is current on itself only (its link is a prefix of every showcase page)."""
    return request.path == reverse("admin:showcase_overview")


def in_transactions(request: HttpRequest) -> bool:
    """"Transactions" is current on its two tabs, Payments and Payouts, and on their records."""
    return any(request.path.startswith(reverse(f"admin:showcase_{name}_changelist")) for name in ("payment", "payout"))


def overdue_invoices(request: HttpRequest) -> int:
    return Invoice.objects.overdue().count()
