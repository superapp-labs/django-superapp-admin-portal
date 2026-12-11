"""How dates read on the showcase's pages (DESIGN_SYSTEM.md §16), as the theme's tables and records read them: the
language's DATETIME_FORMAT / DATE_FORMAT (admin_portal ui/formats: "10 Dec 2026, 23:59", German "10.12.2026, 23:59")
without the year when it is this one ("10 Dec, 23:59")."""

from __future__ import annotations

from datetime import date, datetime

from django.utils import formats, timezone
from django.utils.formats import date_format

from superapp.apps.admin_portal.ui.table import YEAR


def _format(name: str, value: date) -> str:
    found = formats.get_format(name)
    return YEAR.sub("", found) if value.year == timezone.localdate().year else found


def short_datetime(value: datetime) -> str:
    local = timezone.localtime(value) if timezone.is_aware(value) else value
    return date_format(local, _format("DATETIME_FORMAT", local))


def short_date(value: date) -> str:
    return date_format(value, _format("DATE_FORMAT", value))
