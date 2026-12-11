"""Cells the showcase's lists share (DESIGN_SYSTEM.md §10): the key amount column, IDs, status badge colours."""

from __future__ import annotations

from decimal import Decimal

from django.utils.html import format_html
from django.utils.safestring import SafeString

from ..services.money import format_money
from ..statuses import (  # noqa: F401  (the admins import them from here)
    ACTIVE_LABELS,
    INVOICE_LABELS,
    PAYMENT_LABELS,
    PAYOUT_LABELS,
    SUBSCRIPTION_LABELS,
)


def money_cell(amount: Decimal | None, currency: str) -> SafeString:
    """The key column: "€24.00" strong and tabular, the currency code after it in grey ("€24.00 EUR")."""
    return format_html(
        '<span class="el-num el-strong">{}</span> <span class="el-muted">{}</span>',
        format_money(amount, currency),
        currency,
    )


def id_cell(public_id: str) -> SafeString:
    return format_html('<span class="el-mono">{}</span>', public_id)


def muted_cell(text: str) -> SafeString:
    """Subdued, truncated text with the whole of it as a tooltip (descriptions)."""
    return format_html('<span class="el-muted truncate" title="{}">{}</span>', text, text) if text else SafeString("")
