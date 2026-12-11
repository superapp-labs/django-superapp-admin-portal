"""Customers: the list with each one's spend (one query), and a record page laid out like Stripe's: their payments,
subscriptions and invoices as tables in the main column (`ui_related`), notes and recent activity under them, the
details, insights and metadata on the right."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from django.contrib import admin
from django.contrib.admin import DateFieldListFilter
from django.db import models
from django.db.models import Q
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.pages import DetailRow, QuickFilter
from superapp.apps.admin_portal.ui.record_actions import ObjectAction
from superapp.apps.admin_portal.ui.structured_input import StructuredInput

from .. import inputs
from ..models import Customer, Invoice, Payment
from ..resources import CustomerResource
from ..services.dates import short_date
from ..services.money import format_money
from .display import id_cell, money_cell

RECENT_DAYS = 30


def recent_q() -> Q:
    return Q(created__gte=timezone.now() - timezone.timedelta(days=RECENT_DAYS))


@admin.register(Customer, site=superapp_admin_site)
class CustomerAdmin(SuperAppModelAdmin):
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    list_display = (
        "name",
        "email",
        "country",
        "spend_cell",
        "payment_count_cell",
        "created",
        "public_id_cell",
        "phone",
    )
    default_hidden_columns = ("public_id_cell", "phone")
    list_filter = ("country", ("created", DateFieldListFilter), "currency")
    search_fields = ("name", "email", "public_id", "phone")
    resource_classes = [CustomerResource]

    ui_summary = _("The people and businesses that pay you.")
    ui_add_label = _("Add customer")
    ui_add_fields = ("name", "email", "phone", "country", "tags")
    ui_add_summary = _("Add the details you have; you can change them later.")
    ui_quick_filters = (
        QuickFilter("recent", _("Recent customers"), q=recent_q),
        QuickFilter("credit", _("With credit"), q=Q(balance__lt=0)),
        QuickFilter("owing", _("Owing"), q=Q(balance__gt=0)),
    )
    empty_state = _("No customers yet.")

    readonly_fields = ("public_id", "created", "spend_cell")
    fieldsets = (
        (_("Account information"), {"fields": ("name", "email", "phone", "country"), "classes": ("ui-aside",)}),
        (_("Billing"), {"fields": ("balance", "currency", "tags"), "classes": ("ui-aside",)}),
        (_("Metadata"), {"fields": ("metadata",), "classes": ("ui-aside",)}),
    )
    ui_related = (
        ("payments", {"columns": ("amount_cell", "status_badge", "description_cell", "created")}),
        ("subscriptions", {"columns": ("product_cell", "status_badge", "price", "current_period_end")}),
        ("invoices", {"columns": ("total_cell", "status_badge", "number_cell", "due_date")}),
    )
    ui_notes = True
    ui_metadata_field = "metadata"

    def formfield_for_dbfield(self, db_field: Any, request: HttpRequest, **kwargs: Any) -> Any:
        if db_field.name == "metadata":
            kwargs["widget"] = StructuredInput(kind="map")
        if db_field.name == "tags":
            kwargs["widget"] = inputs.widget("TagsInput", lambda: StructuredInput(kind="list"))
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def get_queryset(self, request: HttpRequest) -> models.QuerySet[Customer]:
        return super().get_queryset(request).with_spend()

    # ---------------------------------------------------------------- columns
    @display(description=_("Total spend"), ordering="total_spend")
    def spend_cell(self, obj: Customer) -> str:
        return money_cell(getattr(obj, "total_spend", None), obj.currency)

    @display(description=_("Payments"), ordering="payment_count")
    def payment_count_cell(self, obj: Customer) -> int:
        return getattr(obj, "payment_count", 0)

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Customer) -> str:
        return id_cell(obj.public_id)

    # ---------------------------------------------------------------- record page
    def get_ui_detail_facts(self, request: HttpRequest, obj: Customer) -> list[DetailRow]:
        return [DetailRow(_("Email"), obj.email, copy=True)]

    def get_ui_details(self, request: HttpRequest, obj: Customer) -> list[DetailRow]:
        return [
            DetailRow(_("ID"), obj.public_id, mono=True, copy=True),
            DetailRow(_("Customer since"), short_date(timezone.localtime(obj.created).date())),
        ]

    def get_ui_insights(self, request: HttpRequest, obj: Customer) -> list[DetailRow]:
        if not getattr(obj, "payment_count", 0):
            return []
        return [
            DetailRow(_("Total spend"), format_money(getattr(obj, "total_spend", 0), obj.currency, code=True)),
            DetailRow(_("Payments"), obj.payment_count),
        ]

    def get_object_actions(self, request: HttpRequest, obj: Customer) -> list[ObjectAction]:
        """"Create payment" and "Create invoice" for this customer (filled in), then Edit, history, Delete."""
        site = self.admin_site
        actions = []
        for model, label, container in ((Payment, _("Create payment"), "drawer"), (Invoice, _("Create invoice"), "page")):
            related = site._registry.get(model)
            if related is not None and related.has_add_permission(request):
                url = reverse(f"admin:showcase_{model._meta.model_name}_add") + "?" + urlencode({"customer": obj.pk})
                actions.append(ObjectAction(label, url, container=container))
        return actions + super().get_object_actions(request, obj)
