"""Invoices: the list by status, lines edited inline, "Send invoice" and "Void invoice"."""

from __future__ import annotations

from typing import Any

from django.contrib import admin, messages
from django.contrib.admin import DateFieldListFilter
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from unfold.decorators import action, display
from unfold.enums import ActionVariant

from superapp.apps.admin_portal.admin import SuperAppModelAdmin, SuperAppTabularInline
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.admin import confirm_dialog
from superapp.apps.admin_portal.ui.pages import DetailRow, QuickFilter

from ..models import Invoice, InvoiceLine, InvoiceStatus
from ..services import invoices
from ..services.money import format_money
from .display import INVOICE_LABELS, id_cell, money_cell


def past_due_q() -> Q:
    return Q(status=InvoiceStatus.OPEN, due_date__lt=timezone.localdate())


class InvoiceLineInline(SuperAppTabularInline):
    model = InvoiceLine
    fields = ("description", "quantity", "unit_amount", "amount_cell")
    readonly_fields = ("amount_cell",)
    extra = 0
    min_num = 1
    display_copy_action = True
    display_paste_action = True

    @display(description=_("Amount"))
    def amount_cell(self, obj: InvoiceLine) -> str:
        currency = obj.invoice.currency if obj.invoice_id else ""
        return format_money(obj.amount, currency) if obj.pk else "-"

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("invoice")


@admin.register(Invoice, site=superapp_admin_site)
class InvoiceAdmin(SuperAppModelAdmin):
    ui_create_description = _("Bill a customer for one-off items")  # the Create menu's line
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    list_display = (
        "total_cell",
        "status_badge",
        "number_cell",
        "customer_email",
        "due_date",
        "created",
        "public_id_cell",
    )
    default_hidden_columns = ("public_id_cell",)
    list_filter = ("status", ("created", DateFieldListFilter), ("due_date", DateFieldListFilter), "currency")
    search_fields = ("number", "public_id", "customer__email", "customer__name")
    list_select_related = ("customer",)
    inlines = (InvoiceLineInline,)

    ui_summary = _("What your customers owe you, and what they paid.")
    ui_add_label = _("Create invoice")
    ui_quick_filters = (
        QuickFilter("draft", _("Draft"), q=Q(status=InvoiceStatus.DRAFT)),
        QuickFilter("open", _("Open"), q=Q(status=InvoiceStatus.OPEN)),
        QuickFilter("past_due", _("Past due"), q=past_due_q),
        QuickFilter("paid", _("Paid"), q=Q(status=InvoiceStatus.PAID)),
        QuickFilter("void", _("Void"), q=Q(status=InvoiceStatus.VOID), more=True),
        QuickFilter("uncollectible", _("Uncollectible"), q=Q(status=InvoiceStatus.UNCOLLECTIBLE), more=True),
    )
    empty_state = _("No invoices yet.")

    actions_row = ["send_invoice"]
    actions_detail = ["send_invoice", "void_invoice"]

    readonly_fields = ("public_id", "number", "total_cell", "created")
    fieldsets = (
        (_("Invoice"), {"fields": ("customer", "currency", "due_date", "status")}),
        (_("Details"), {"fields": ("public_id", "number", "total_cell", "created"), "classes": ("ui-aside",)}),
    )

    @display(description=_("Total"), ordering="total")
    def total_cell(self, obj: Invoice) -> str:
        return money_cell(obj.total, obj.currency)

    @display(description=_("Status"), ordering="status", label=INVOICE_LABELS)
    def status_badge(self, obj: Invoice) -> tuple[str, str]:
        if obj.is_overdue:
            return InvoiceStatus.UNCOLLECTIBLE, _("Past due")
        return obj.status, obj.get_status_display()

    @display(description=_("Number"), ordering="number")
    def number_cell(self, obj: Invoice) -> str:
        return id_cell(obj.number)

    @display(description=_("Customer"), ordering="customer__email")
    def customer_email(self, obj: Invoice) -> str:
        return obj.customer.email

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Invoice) -> str:
        return id_cell(obj.public_id)

    def get_ui_detail_title(self, request: HttpRequest, obj: Invoice) -> str:
        return format_money(obj.total, obj.currency, code=True)

    def get_ui_detail_summary(self, request: HttpRequest, obj: Invoice) -> str:
        return _("Invoice %(number)s to %(customer)s.") % {"number": obj.number, "customer": obj.customer}

    def get_ui_details(self, request: HttpRequest, obj: Invoice) -> list[DetailRow]:
        return [
            DetailRow(_("ID"), obj.public_id, mono=True, copy=True),
            DetailRow(
                _("Customer"),
                obj.customer.email,
                href=reverse("admin:showcase_customer_change", args=(obj.customer_id,)),
            ),
        ]

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("customer")

    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: bool) -> None:
        super().save_related(request, form, formsets, change)
        invoices.recalculate_total(form.instance)

    @action(description=_("Send invoice"), icon="mail", permissions=["change"])
    def send_invoice(self, request: HttpRequest, object_id: str) -> HttpResponse:
        try:
            invoices.send(int(object_id), request=request)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            messages.success(request, _("Invoice sent"))
        return HttpResponseRedirect(reverse("admin:showcase_invoice_change", args=(object_id,)))

    @action(
        description=_("Void invoice"),
        icon="cancel",
        permissions=["change"],
        variant=ActionVariant.DANGER,
        dialog=confirm_dialog(
            _("Void invoice?"),
            _("Void invoice"),
            description=_("The customer no longer owes this amount. A void invoice can't be opened again."),
            danger=True,
        ),
    )
    def void_invoice(self, request: HttpRequest, form: Any, object_id: str) -> HttpResponse:
        try:
            invoices.void(int(object_id), request=request)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            messages.success(request, _("Invoice voided"))
        return HttpResponseRedirect(reverse("admin:showcase_invoice_change", args=(object_id,)))
