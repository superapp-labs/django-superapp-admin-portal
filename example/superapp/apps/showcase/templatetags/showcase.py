"""Template filters of the showcase's pages: money, status tones and short dates (DESIGN_SYSTEM.md §16)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from django import template
from django.utils import timezone

from ..services.dates import short_date, short_datetime
from ..services.money import format_money
from ..statuses import tone_of

register = template.Library()


@register.filter
def money(amount: Decimal | None, currency: str) -> str:
    """{{ payment.amount|money:payment.currency }} → "€24.00"."""
    return format_money(amount, currency)


@register.filter
def money_code(amount: Decimal | None, currency: str) -> str:
    """{{ payment.amount|money_code:payment.currency }} → "€24.00 EUR"."""
    return format_money(amount, currency, code=True)


@register.filter
def tone(status: str, kind: str) -> str:
    """{{ payment.status|tone:"payment" }} → the pill's tone ("ok", "bad", ...)."""
    return tone_of(kind, status)


@register.filter
def short(value: datetime | date | None) -> str:
    """ "3 Jan, 15:25" (a date and time) or "3 Jan" (a date), the theme's formats; the year when it isn't this one."""
    if value is None:
        return ""
    return short_datetime(value) if isinstance(value, datetime) else short_date(value)


@register.filter
def short_day(value: datetime | date | None) -> str:
    """A bucket's day without its time: "3 Jan"; the year when it isn't this one."""
    if value is None:
        return ""
    day = timezone.localtime(value).date() if isinstance(value, datetime) else value
    return short_date(day)
