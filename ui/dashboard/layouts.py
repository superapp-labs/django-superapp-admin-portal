"""Each person's arrangement of a dashboard (admin_portal.DashboardLayout): the widgets in their order, each at the
size the person gave it.

    arrangement(request, page, widgets)   what the person sees: their saved slugs they may still see, else the defaults
    sizes(request, page)                  the cards the person resized: {slug: span of the grid's 6 columns}
    save(user, page, slugs)               keep a new arrangement (one row per person and dashboard); sizes stay
    resize(user, page, slug, span, shown) keep one card's size (registry.SIZES); the arrangement as shown
    choose(current, chosen)               the catalogue's Apply: kept ones stay in place, new ones go last

Stored as a JSON list: a widget's slug, or {"slug": ..., "span": ...} for a card the person resized (rows saved
before sizes existed are plain slugs). Every function reads and writes the given person's row only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.db import transaction

from ..models import DashboardLayout
from .registry import SIZES, defaults

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.http import HttpRequest

    from .registry import Widget


def _entries(found: Any) -> list[tuple[str, int | None]]:
    """(slug, span or None) for each stored entry, in order; anything else is skipped."""
    entries = []
    for item in found if isinstance(found, list) else []:
        if isinstance(item, str):
            entries.append((item, None))
        elif isinstance(item, dict) and isinstance(item.get("slug"), str):
            span = item.get("span")
            entries.append((item["slug"], span if span in SIZES else None))
    return entries


def _stored_entries(user: Any, page: str) -> list[tuple[str, int | None]] | None:
    """The person's saved entries (None: never saved, the defaults apply)."""
    found = DashboardLayout.objects.filter(user=user, page=page).values_list("layout", flat=True).first()
    return _entries(found) if isinstance(found, list) else None


def stored(user: Any, page: str) -> list[str] | None:
    """The person's saved slugs (None: never saved, the defaults apply)."""
    entries = _stored_entries(user, page)
    return None if entries is None else [slug for slug, _span in entries]


def _read(request: HttpRequest, page: str) -> list[tuple[str, int | None]] | None:
    """The person's saved entries, read once per request."""
    memo: dict[str, Any] = request.__dict__.setdefault("_ui_dashboard_entries", {})
    if page not in memo:
        memo[page] = _stored_entries(request.user, page)
    return memo[page]  # type: ignore[no-any-return]


def arrangement(request: HttpRequest, page: str, widgets: dict[str, Widget]) -> list[str]:
    """The slugs the person sees, in order: their saved ones they may still see (a widget gone from the code, or one
    they lost the permission for, drops out), else the dashboard's defaults."""
    saved = _read(request, page)
    chosen = defaults(widgets) if saved is None else [slug for slug, _span in saved]
    return list(dict.fromkeys(slug for slug in chosen if slug in widgets))


def sizes(request: HttpRequest, page: str) -> dict[str, int]:
    """The spans the person chose, by slug (a card they never resized keeps its widget's own)."""
    return {slug: span for slug, span in _read(request, page) or [] if span is not None}


def _layout(slugs: Iterable[str], spans: dict[str, int]) -> list[Any]:
    return [{"slug": slug, "span": spans[slug]} if slug in spans else slug for slug in dict.fromkeys(slugs)]


def save(user: Any, page: str, slugs: Iterable[str]) -> list[str]:
    """Keep the person's arrangement of the dashboard (each slug once), each card at the size they gave it; the row
    is made on the first save."""
    with transaction.atomic():
        row = DashboardLayout.objects.select_for_update().filter(user=user, page=page).first()
        spans = {slug: span for slug, span in _entries(row.layout if row else []) if span is not None}
        layout = _layout(slugs, spans)
        DashboardLayout.objects.update_or_create(user=user, page=page, defaults={"layout": layout})
    return list(dict.fromkeys(slugs))


def resize(user: Any, page: str, slug: str, span: int, shown: Iterable[str]) -> None:
    """Keep one card's size (a span of SIZES) in the person's arrangement; `shown` is the arrangement they see,
    saved with it (the defaults, until they first change something)."""
    if span not in SIZES:
        msg = f"A card spans one of {tuple(SIZES)} columns, not {span!r}."
        raise ValueError(msg)
    with transaction.atomic():
        row = DashboardLayout.objects.select_for_update().filter(user=user, page=page).first()
        spans = {s: n for s, n in _entries(row.layout if row else []) if n is not None}
        spans[slug] = span
        DashboardLayout.objects.update_or_create(user=user, page=page, defaults={"layout": _layout(shown, spans)})


def choose(current: Iterable[str], chosen: Iterable[str]) -> list[str]:
    """The catalogue's choice applied to the current arrangement: the ones still chosen keep their place, the newly
    chosen follow in the catalogue's order."""
    picked = list(dict.fromkeys(chosen))
    kept = [slug for slug in current if slug in picked]
    return kept + [slug for slug in picked if slug not in kept]
