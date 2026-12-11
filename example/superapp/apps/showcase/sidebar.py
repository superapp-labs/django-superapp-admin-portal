"""The sidebar's badges (settings.py "count"): one indexed count each, run on every admin page."""

from __future__ import annotations

from django.http import HttpRequest

from .models import Invoice, Payment


def payments_needing_attention(request: HttpRequest) -> int:
    """Disputed and uncaptured payments: someone has to act on them."""
    return Payment.objects.needs_attention().count()


def overdue_invoices(request: HttpRequest) -> int:
    return Invoice.objects.overdue().count()
