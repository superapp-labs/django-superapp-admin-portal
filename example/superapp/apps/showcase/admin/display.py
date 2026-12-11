"""Cells the showcase's lists share (DESIGN_SYSTEM.md §10): the key amount column, IDs, status badge colours."""

from __future__ import annotations

from decimal import Decimal

from django.utils.html import format_html
from django.utils.safestring import SafeString
from django.utils.translation import gettext_lazy as _

from ..services.money import format_money
from ..statuses import (  # noqa: F401  (the admins import them from here)
    ACTIVE_LABELS,
    INVOICE_LABELS,
    PAYMENT_LABELS,
    PAYOUT_LABELS,
    SUBSCRIPTION_LABELS,
)


# Stripe's Transactions: Payments and Payouts as one section, its lists as tabs under one title (ui_section).
TRANSACTIONS = (_("Transactions"), ("showcase.payment", "showcase.payout"))


def money_cell(amount: Decimal | None, currency: str) -> SafeString:
    """An amount: "€24.00" tabular, the currency code after it in grey ("€24.00 EUR"); 600 in the key column (the
    table's), 400 elsewhere, as Stripe's."""
    return format_html(
        '<span class="el-num">{}</span> <span class="el-muted">{}</span>',
        format_money(amount, currency),
        currency,
    )


def id_cell(public_id: str) -> SafeString:
    return format_html('<span class="el-mono">{}</span>', public_id)

