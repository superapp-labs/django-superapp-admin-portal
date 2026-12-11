"""A record's page in the theme (themes/stripe/DESIGN_SYSTEM.md §8 Detail): what UIDetailMixin adds to Django's change
form besides its cards.

- `status_badge`: the record's status as the list shows it (the admin's `ui_status_column`, else its first
  `@display(label=...)` column), next to the title;
- `rail_rows`: the summary rail's "Details": the record's ID (mono, with copy), the admin's own rows
  (`ui_details` / get_ui_details), its timestamps (created / updated fields) and links to the records it belongs
  to (foreign keys whose admin is on the same site). Only fields the page shows this person (its fieldsets for
  the request), and only related records their admin lets this person view: nothing else is named;
- `inline_modules`: each inline as a module: a mini table of its saved rows in read mode, "View all" to its own
  list filtered to this record, and the inline's own form behind Edit.

All of it reads the record the change view fetched (its foreign keys once each, as the cards do): nothing per row.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from django.contrib.admin.utils import flatten_fieldsets, lookup_field
from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.urls import NoReverseMatch, reverse
from django.utils.text import capfirst
from django.utils.translation import gettext as _
from unfold.utils import display_for_label

from superapp.apps.admin_portal.ui.pages import DetailRow
from superapp.apps.admin_portal.ui.table import short_date

if TYPE_CHECKING:
    from django.http import HttpRequest
    from django.utils.safestring import SafeString

# Field names that hold a record's timestamps (any DateTimeField with auto_now / auto_now_add counts too).
TIMESTAMPS = ("created", "created_at", "date_created", "updated", "updated_at", "modified", "modified_at", "date_joined")
# Rows a module's mini table shows before "View all".
INLINE_ROWS = 10


def status_badge(model_admin: Any, request: HttpRequest, obj: Any) -> SafeString | str:
    """The record's status badge, from the list's status column; "" when the list has none."""
    names = list(model_admin.get_list_display(request))
    wanted = getattr(model_admin, "ui_status_column", None)
    for name in names:
        attr = getattr(model_admin, name, None) if isinstance(name, str) else name
        if (wanted and name == wanted) or (not wanted and getattr(attr, "label", False)):
            try:
                _field, attr, value = lookup_field(name, obj, model_admin)
            except (AttributeError, ObjectDoesNotExist):
                return ""
            label = getattr(attr, "label", None)
            if value in (None, ""):
                return ""
            return display_for_label(value, "", label) if label else str(value)
    return ""


def _admin_url(site_name: str, opts: Any, name: str, *args: Any) -> str:
    try:
        return reverse(f"{site_name}:{opts.app_label}_{opts.model_name}_{name}", args=args)
    except NoReverseMatch:
        return ""


def shown_fields(model_admin: Any, request: HttpRequest, obj: Any) -> set[str]:
    """The fields the record's page shows this person: its fieldsets for this request (readonly fields included
    where the page draws them). A field the admin leaves out (`exclude`, not in fields or fieldsets) is none."""
    return set(flatten_fieldsets(model_admin.get_fieldsets(request, obj)))


def _timestamps(obj: Any, shown: set[str]) -> list[DetailRow]:
    rows = []
    for found in obj._meta.concrete_fields:
        if not isinstance(found, models.DateTimeField) or found.name not in shown:
            continue
        automatic = getattr(found, "auto_now", False) or getattr(found, "auto_now_add", False)
        if not automatic and found.name not in TIMESTAMPS:
            continue
        value = getattr(obj, found.attname, None)
        if isinstance(value, dt.datetime):
            rows.append(DetailRow(capfirst(str(found.verbose_name)), short_date(value)))
    return rows


def _related(model_admin: Any, request: HttpRequest, obj: Any, shown: set[str], labels: set[str]) -> list[DetailRow]:
    """Links to the records this one belongs to: foreign keys the page shows, whose admin is on the same site and
    lets this person view that record. Any other one has no row (its name would tell what they may not see)."""
    site = model_admin.admin_site
    rows = []
    for found in obj._meta.concrete_fields:
        if not isinstance(found, models.ForeignKey) or found.name not in shown:
            continue
        related_admin = site._registry.get(found.related_model)
        label = capfirst(str(found.verbose_name))
        if related_admin is None or label in labels or getattr(obj, found.attname, None) is None:
            continue
        related = getattr(obj, found.name)
        if not related_admin.has_view_permission(request, related):
            continue
        href = _admin_url(site.name, found.related_model._meta, "change", related.pk)
        rows.append(DetailRow(label, str(related), href=href))
    return rows


def own_id(rows: list[DetailRow]) -> Any:
    """The record's ID as the admin names it in its own rows (a row labelled "ID": a public ID such as "pi_3Nx…"),
    or None."""
    label = str(_("ID")).casefold()
    return next((row.value for row in rows if str(row.label).casefold() == label and row.value), None)


def record_id(model_admin: Any, request: HttpRequest, obj: Any) -> Any:
    """The ID the page header shows: the admin's own (own_id), else the primary key."""
    found = own_id(list(model_admin.get_ui_details(request, obj)))
    return obj.pk if found is None else found


def rail_rows(model_admin: Any, request: HttpRequest, obj: Any) -> list[DetailRow]:
    """The summary rail's "Details": ID (unless the admin's rows name one), the admin's own rows, timestamps, then
    related records (only what the page shows this person, and records they may view)."""
    own = list(model_admin.get_ui_details(request, obj))
    labels = {str(row.label) for row in own}
    shown = shown_fields(model_admin, request, obj)
    rows = own if own_id(own) is not None else [DetailRow(_("ID"), str(obj.pk), mono=True, copy=True), *own]
    rows += [row for row in _timestamps(obj, shown) if str(row.label) not in labels]
    rows += _related(model_admin, request, obj, shown, labels | {str(row.label) for row in rows})
    return rows


@dataclass
class InlineModule:
    """One inline as a module of the record page."""

    card: str  # its key for elEditCards ("inline-1")
    title: str
    formset: Any  # the InlineAdminFormSet: drawn by its own template behind Edit
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    count: int = 0
    view_all: str = ""
    editable: bool = False
    errors: bool = False


def _read_row(inline_form: Any) -> tuple[list[str], list[Any]]:
    """An inline form's labels and values as read mode shows them (ui_value: choices' labels, related names)."""
    from superapp.apps.admin_portal.templatetags.ui import ui_value  # noqa: PLC0415

    labels, values = [], []
    for fieldset in inline_form:
        for line in fieldset:
            for admin_field in line:
                if admin_field.is_readonly:
                    labels.append(capfirst(str(admin_field.field["label"])))
                    values.append(admin_field.contents())
                elif not admin_field.field.is_hidden:
                    labels.append(capfirst(str(admin_field.field.label)))
                    value = ui_value(admin_field.field)
                    values.append(short_date(value) if isinstance(value, dt.date) else value)
    return labels, values


def _view_all(model_admin: Any, obj: Any, formset: Any) -> str:
    """The inline model's own list, filtered to this record (its foreign key), when its admin is on the site."""
    site = model_admin.admin_site
    model = formset.formset.model
    fk = getattr(formset.formset, "fk", None)
    if model not in site._registry or fk is None:
        return ""
    url = _admin_url(site.name, model._meta, "changelist")
    return f"{url}?{fk.name}={obj.pk}" if url else ""


def inline_modules(model_admin: Any, obj: Any, inline_admin_formsets: Any) -> list[InlineModule]:
    modules = []
    for index, formset in enumerate(inline_admin_formsets or (), start=1):
        saved = [form for form in formset if getattr(form, "original", None) is not None]
        columns, rows = [], []
        for inline_form in saved[:INLINE_ROWS]:
            labels, values = _read_row(inline_form)
            columns = columns or labels
            rows.append(values)
        errors = bool(formset.formset.total_error_count()) if formset.formset.is_bound else False
        modules.append(
            InlineModule(
                card=f"inline-{index}",
                title=capfirst(str(formset.opts.verbose_name_plural)),
                formset=formset,
                columns=columns,
                rows=rows,
                count=len(saved),
                view_all=_view_all(model_admin, obj, formset),
                editable=bool(formset.has_change_permission or formset.has_add_permission or formset.has_delete_permission),
                errors=errors,
            )
        )
    return modules
