"""How amounts read: "€24.00 EUR" in tables where currencies mix, "€24.00" where they don't (DESIGN_SYSTEM.md §16)."""

from __future__ import annotations

from decimal import Decimal

from django.utils.formats import number_format

from ..models.money import CURRENCY_SYMBOLS


def format_money(amount: Decimal | int | float | None, currency: str, *, code: bool = False) -> str:
    """``amount`` with the currency's symbol and two decimals, the code after it when ``code``."""
    if amount is None:
        return ""
    symbol = CURRENCY_SYMBOLS.get(currency, "")
    value = Decimal(amount)
    sign = "−" if value < 0 else ""
    shown = f"{sign}{symbol}{number_format(abs(value), 2, force_grouping=True)}"
    return f"{shown} {currency}" if code else shown


def money_text(amount: Decimal | int | float | None, currency: str) -> str:
    """Money as the record pages write it ("€13,672.76 EUR"): the project's SUPERAPP_MONEY_FORMAT."""
    return format_money(amount, currency, code=True)
