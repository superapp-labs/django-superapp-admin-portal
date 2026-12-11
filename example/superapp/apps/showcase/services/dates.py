"""How dates read on the showcase's pages (DESIGN_SYSTEM.md §16): the project's formats, day first with a 24-hour
clock, the year only when it isn't this one ("10 Dec, 14:11", "10 Dec", "3 Jan 2025"): admin_portal's own
(ui.table.short_text), so the showcase writes dates as its tables and record pages do."""

from __future__ import annotations

from datetime import date, datetime

from superapp.apps.admin_portal.ui.table import short_text


def short_datetime(value: datetime) -> str:
    return short_text(value)


def short_date(value: date) -> str:
    return short_text(value)
