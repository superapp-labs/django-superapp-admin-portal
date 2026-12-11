"""How dates read on the showcase's pages (DESIGN_SYSTEM.md §16): "Jan 3, 3:25 PM" this year, "Jan 3, 2025"
before; a 24-hour clock where the language prefers it."""

from __future__ import annotations

from datetime import date, datetime

from django.utils import timezone, translation
from django.utils.formats import date_format

# (this year with the time, another year, a day without the time)
FORMATS = {
    "en": ("M j, g:i A", "M j, Y", "M j"),
    "de": ("j. M, H:i", "j. M Y", "j. M"),
}


def _formats() -> tuple[str, str, str]:
    language = (translation.get_language() or "en")[:2]
    return FORMATS.get(language, FORMATS["en"])


def short_datetime(value: datetime) -> str:
    local = timezone.localtime(value) if timezone.is_aware(value) else value
    this_year, other_year, _day = _formats()
    return date_format(local, this_year if local.year == timezone.localdate().year else other_year)


def short_date(value: date) -> str:
    _this_year, other_year, day = _formats()
    return date_format(value, day if value.year == timezone.localdate().year else other_year)
