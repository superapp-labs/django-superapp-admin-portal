"""The list's Export dialog, Stripe's (README.md "Import and export"; DESIGN_SYSTEM.md §10 "Export"):

- **Date range**: radios that say the dates they cover ("Last 7 days · 5 Dec 2026 → 11 Dec 2026"), and Custom with
  the date range control, on the admin's `get_ui_export_date_field` (`ui_export_date_field`, else the first date
  field in list_filter, else `date_hierarchy`; none: no date range).
  The range is worked out on the server from the radio's key, on top of the list's search, filters and view.
- **Columns**: "Default (N)" (the list's visible columns), "All columns (M)" or "Custom", whose boxes are grouped by
  the admin's fieldsets, each group with its own "Select all".
- **CSV** is streamed (rows written as they are read, in chunks; no file held in memory), each cell guarded against
  formulas (exchange_formats.neutralise). Every format writes date-time columns in UTC and says so in their names
  ("Created (UTC)").
"""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from django.db import models
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from import_export.widgets import DateTimeWidget

from superapp.apps.admin_portal.components.inputs.date_range_picker import (
    date_range_picker,
    periods,
    range_label,
    read_range,
)
from superapp.apps.admin_portal.ui.exchange_formats import neutralise

if TYPE_CHECKING:
    from collections.abc import Iterator

    from django.http import HttpRequest

RANGE_FIELD = "ui_range"
START_FIELD, END_FIELD = "ui_range_start", "ui_range_end"
COLUMNS_FIELD = "ui_columns"
# Stripe's export ranges, in its order (keys of components/inputs/date_range_picker.py RANGES).
RANGE_PRESETS = (
    ("today", gettext_lazy("Today")),
    ("month_to_date", gettext_lazy("Current month")),
    ("last_7_days", gettext_lazy("Last 7 days")),
    ("last_4_weeks", gettext_lazy("Last 4 weeks")),
    ("last_month", gettext_lazy("Last month")),
)
UTC_SUFFIX = " (UTC)"


@dataclass
class RangeChoice:
    key: str
    label: str
    dates: str = ""
    checked: bool = False


@dataclass
class ColumnGroup:
    title: str
    boxes: list[Any] = field(default_factory=list)


def date_field(admin: Any, request: HttpRequest) -> str:
    """The field an export's date range applies to ("" for none): the admin's `get_ui_export_date_field` (an admin
    without the theme's list: its `date_hierarchy`), when it names a date or date-time field of the model."""
    getter = getattr(admin, "get_ui_export_date_field", None)
    name = getter(request) if getter else admin.date_hierarchy
    if not name:
        return ""
    try:
        model_field = admin.model._meta.get_field(str(name))
    except Exception:  # noqa: BLE001 - a typo in the admin's option: no date range rather than an error
        return ""
    return str(name) if isinstance(model_field, models.DateField) else ""


def range_choices(request: HttpRequest, today: dt.date | None = None) -> list[RangeChoice]:
    """The date range radios, each with the dates it covers; the posted one (else "All") checked."""
    today = today or timezone.localdate()
    wanted = str(request.POST.get(RANGE_FIELD) or "all")
    found = [RangeChoice(p.key, p.label, range_label(p.start, p.end)) for p in periods(RANGE_PRESETS, today)]
    found += [RangeChoice("all", _("All")), RangeChoice("custom", _("Custom"))]
    for choice in found:
        choice.checked = choice.key == wanted
    if not any(choice.checked for choice in found):
        found[-2].checked = True
    return found


def custom_picker(request: HttpRequest) -> Any:
    start, end = read_range(request.POST, START_FIELD, END_FIELD)
    return date_range_picker(START_FIELD, END_FIELD, start, end, presets=(), months=1, inline=True)


def posted_range(request: HttpRequest, today: dt.date | None = None) -> tuple[dt.date | None, dt.date | None]:
    """The dates the posted radio covers, worked out here (never dates sent for a preset); (None, None): all."""
    key = str(request.POST.get(RANGE_FIELD) or "all")
    if key == "custom":
        return read_range(request.POST, START_FIELD, END_FIELD)
    found = periods([key], today or timezone.localdate()) if key in dict(RANGE_PRESETS) else []
    return (found[0].start, found[0].end) if found else (None, None)


def within_range(admin: Any, request: HttpRequest, queryset: models.QuerySet[Any]) -> models.QuerySet[Any]:
    """The rows whose date field falls in the posted range (days in the current time zone)."""
    name = date_field(admin, request)
    start, end = posted_range(request)
    if not name or not (start or end):
        return queryset
    lookup = f"{name}__date" if isinstance(admin.model._meta.get_field(name), models.DateTimeField) else name
    if start:
        queryset = queryset.filter(**{f"{lookup}__gte": start})
    if end:
        queryset = queryset.filter(**{f"{lookup}__lte": end})
    return queryset


def column_groups(admin: Any, request: HttpRequest, form: Any) -> list[ColumnGroup]:
    """The export's boxes grouped by the admin's fieldsets (a field in none: "Other"), in the resource's order."""
    resources = {resource.__name__: resource for resource in getattr(form, "resources", ())}
    fieldsets = admin.get_fieldsets(request)
    where: dict[str, str] = {}
    for title, options in fieldsets:
        for line in options.get("fields", ()):
            for name in line if isinstance(line, (list, tuple)) else (line,):
                where.setdefault(str(name), str(title or _("Details")))
    groups: dict[str, ColumnGroup] = {}
    many = len(resources) > 1
    for bound in form:
        if not getattr(bound.field, "is_selectable_field", False):
            continue
        resource = resources.get(bound.field.resource_name)
        name = bound.name.removeprefix(f"{bound.field.resource_name.lower()}_")
        attribute = name
        if resource is not None:
            column = resource.fields.get(name) if hasattr(resource, "fields") else None
            attribute = str(getattr(column, "attribute", None) or name)
        title = where.get(attribute.split("__")[0], _("Other"))
        if many and resource is not None:
            title = f"{resource.get_display_name()} · {title}"
        groups.setdefault(title, ColumnGroup(title)).boxes.append(bound)
    other = [group for key, group in groups.items() if key.endswith(str(_("Other")))]
    return [group for group in groups.values() if group not in other] + other


# ------------------------------------------------------------------------------------------------- dates in UTC
def utc_columns(resource: Any, export_fields: Any) -> list[bool]:
    """Which of the export's columns hold date-times (written in UTC)."""
    columns = resource.get_export_fields(export_fields)
    return [isinstance(getattr(column, "widget", None), DateTimeWidget) for column in columns]


def utc_headers(headers: list[str], marks: list[bool]) -> list[str]:
    pairs = zip(headers, marks, strict=False)
    return [f"{name}{UTC_SUFFIX}" if utc and not name.endswith(UTC_SUFFIX) else name for name, utc in pairs]


def export_in_utc(resource: Any, queryset: Any, export_fields: Any, **kwargs: Any) -> Any:
    """The library's export (a tablib Dataset), its date-times in UTC and named so."""
    with timezone.override(dt.UTC):
        dataset = resource.export(queryset=queryset, export_fields=export_fields, **kwargs)
    dataset.headers = utc_headers(list(dataset.headers or []), utc_columns(resource, export_fields))
    return dataset


# ------------------------------------------------------------------------------------------------ streamed CSV
def streams(resource: Any, file_format: Any) -> bool:
    """A CSV export of a resource that builds its rows the library's way (no `export` or `after_export` of its own,
    which would need the whole table) is streamed."""
    from import_export.resources import Resource  # noqa: PLC0415

    kind = type(resource)
    return (
        file_format.get_extension() == "csv"
        and not file_format.is_binary()
        and kind.export is Resource.export
        and kind.after_export is Resource.after_export
    )


class _Echo:
    def write(self, value: str) -> str:
        return value


def csv_rows(resource: Any, queryset: Any, export_fields: Any, encoding: str = "utf-8", **kwargs: Any) -> Iterator[bytes]:
    """A CSV file, row by row (StreamingHttpResponse): the headers, then each record, cells neutralised, in UTC and
    the request's language (the generator runs after the view returned)."""
    language = translation.get_language()
    writer = csv.writer(_Echo())

    def rows() -> Iterator[bytes]:
        with translation.override(language), timezone.override(dt.UTC):
            resource.before_export(queryset, **kwargs)
            rows_qs = resource.filter_export(queryset, **kwargs)
            headers = resource.get_export_headers(selected_fields=export_fields)
            yield writer.writerow(utc_headers(headers, utc_columns(resource, export_fields))).encode(encoding)
            for obj in resource.iter_queryset(rows_qs):
                cells = resource.export_resource(obj, selected_fields=export_fields, **kwargs)
                yield writer.writerow([neutralise(cell) for cell in cells]).encode(encoding)

    return rows()
