"""Invoices, the way Stripe's dashboard does them (README.md "Document editor", "Status wizards"):

- "Create invoice" opens the full-page editor (ui/editor.py): customer first (it creates the draft: autosave), then
  currency, the items (summary rows, "Find or add an item" from the catalogue, a sub-form with live maths), payment
  terms, memo and footer; the PDF and email preview beside it. "Review invoice" → "Finalise" or "Finalise and send"
  (sending is never automatic), then the invoice's page.
- The invoice's page: "Edit draft" (the editor) while it is a draft; once finalised only the memo and the footer
  change. "Mark as paid", "Void invoice", "Mark uncollectible" run the status wizard in a drawer; "Issue a credit
  note" is a page of its own; "Duplicate invoice" makes a new draft and opens it in the editor.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Any

from django.contrib import admin, messages
from django.contrib.admin import DateFieldListFilter
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import path, reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html
from django.utils.text import capfirst
from django.utils.translation import gettext as _gettext
from django.utils.translation import gettext_lazy as _
from unfold.decorators import action, display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin, SuperAppTabularInline
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.editor import CatalogueItem, PreviewTab, ReviewOption, is_editor
from superapp.apps.admin_portal.ui.pages import DetailRow, QuickFilter

from .. import inputs
from ..forms.invoice import InvoiceEditorForm, InvoiceLineForm
from ..models import CreditNote, Invoice, InvoiceLine, InvoiceStatus, Price
from ..models.money import ZERO
from ..services import invoices
from ..services.money import format_money
from .display import INVOICE_LABELS, id_cell, money_cell
from .invoice_wizard import InvoiceStatusWizard

CATALOGUE_SIZE = 8
# Statuses whose invoice no longer changes at all (not even its memo or footer).
CLOSED = (InvoiceStatus.PAID, InvoiceStatus.VOID)


def past_due_q() -> Q:
    return Q(status=InvoiceStatus.OPEN, due_date__lt=timezone.localdate())


class InvoiceLineInline(SuperAppTabularInline):
    """The invoice's items: the editor's line items (`ui_line_fields`), a read-only table once it is finalised."""

    model = InvoiceLine
    form = InvoiceLineForm
    fields = ("description", "quantity", "price_cell", "amount_cell")
    readonly_fields = ("price_cell", "amount_cell")
    extra = 0
    ui_line_fields = ("description", "quantity", "unit_amount")

    def get_fields(self, request: HttpRequest, obj: Any = None) -> Any:
        """The editor edits the price; the record page shows it with its currency."""
        return self.ui_line_fields if is_editor(request) else self.fields

    @display(description=_("Unit price"))
    def price_cell(self, obj: InvoiceLine) -> str:
        return self._money(obj, obj.unit_amount)

    @display(description=_("Amount"))
    def amount_cell(self, obj: InvoiceLine) -> str:
        return self._money(obj, obj.amount)

    @staticmethod
    def _money(line: InvoiceLine, amount: Decimal) -> str:
        return format_money(amount, line.invoice.currency) if line.pk else "-"

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("invoice")

    def _draft(self, obj: Invoice | None) -> bool:
        return obj is None or obj.is_draft

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return self._draft(obj) and super().has_add_permission(request, obj)

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return self._draft(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return self._draft(obj) and super().has_delete_permission(request, obj)


class CreditNoteInline(SuperAppTabularInline):
    """The credit notes issued on the invoice (read only: they are issued from their own page)."""

    model = CreditNote
    fields = ("number", "reason", "total", "created")
    readonly_fields = fields
    extra = 0

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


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
    inlines = (InvoiceLineInline, CreditNoteInline)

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

    # The document editor (ui/editor.py).
    ui_editor = "document"
    ui_editor_key_field = "customer"
    ui_editor_autosave = True
    ui_editor_add_title = _("Create invoice")
    ui_editor_edit_label = _("Edit draft")
    ui_editor_fieldsets = (
        (_("Customer"), {"fields": ("customer",)}),
        (_("Currency"), {"fields": ("currency",)}),
        (_("Items"), {
            "fields": (), "classes": ("ui-lines",),
            "description": _("Add one-off items, or products from your catalogue."),
        }),
        (_("Payment"), {"fields": ("days_until_due",)}),
        (_("Additional options"), {
            "fields": ("memo", "footer"),
            "description": _("What the invoice says besides its items."),
        }),
    )  # fmt: skip
    ui_duplicate = True
    ui_wizards = {"status": InvoiceStatusWizard}

    actions_row = ["send_invoice"]
    actions_detail = ["send_invoice"]

    fieldsets = (
        (_("Invoice"), {"fields": ("customer", "currency", "days_until_due", "due_date", "status")}),
        (_("Memo and footer"), {"fields": ("memo", "footer")}),
    )

    # ------------------------------------------------------------------------------------------------ list cells
    @display(description=_("Total"), ordering="total")
    def total_cell(self, obj: Invoice) -> str:
        return money_cell(obj.total, obj.currency)

    @display(description=_("Amount due"))
    def amount_due_cell(self, obj: Invoice) -> str:
        return format_money(obj.amount_due, obj.currency)

    @display(description=_("Status"), ordering="status", label=INVOICE_LABELS)
    def status_badge(self, obj: Invoice) -> tuple[str, str]:
        if obj.is_overdue:
            return InvoiceStatus.UNCOLLECTIBLE, _("Past due")
        return obj.status, obj.get_status_display()

    @display(description=_("Number"), ordering="number")
    def number_cell(self, obj: Invoice) -> str:
        return id_cell(obj.number or _gettext("Draft"))

    @display(description=_("Customer"), ordering="customer__email")
    def customer_email(self, obj: Invoice) -> str:
        return obj.customer.email

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Invoice) -> str:
        return id_cell(obj.public_id)

    # ------------------------------------------------------------------------------------------------ record page
    def get_ui_detail_title(self, request: HttpRequest, obj: Invoice) -> str:
        return obj.number or _gettext("Draft invoice")

    def get_ui_detail_summary(self, request: HttpRequest, obj: Invoice) -> str:
        return _gettext("Billed to %(customer)s · %(total)s") % {
            "customer": obj.customer, "total": format_money(obj.total, obj.currency),
        }  # fmt: skip

    def get_ui_details(self, request: HttpRequest, obj: Invoice) -> list[DetailRow]:
        return [
            DetailRow(_("ID"), obj.public_id, mono=True, copy=True),
            DetailRow(
                _("Customer"),
                obj.customer.email,
                href=reverse("admin:showcase_customer_change", args=(obj.customer_id,)),
            ),
            DetailRow(_("Total"), format_money(obj.total, obj.currency, code=True)),
            DetailRow(_("Amount due"), format_money(obj.amount_due, obj.currency, code=True)),
            *([DetailRow(_("Amount paid"), format_money(obj.amount_paid, obj.currency, code=True))]
              if obj.amount_paid else []),
            *([DetailRow(_("Credited"), format_money(obj.amount_credited, obj.currency, code=True))]
              if obj.amount_credited else []),
            DetailRow(_("Finalised"), date_format(timezone.localtime(obj.finalized_at), "j M Y, H:i")
                      if obj.finalized_at else _gettext("Not yet")),  # fmt: skip
        ]

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("customer")

    def get_form(self, request: HttpRequest, obj: Any = None, change: bool = False, **kwargs: Any) -> Any:
        if is_editor(request):
            kwargs.setdefault("form", InvoiceEditorForm)
        else:  # the memo and the footer edit in the drawer (a widget without scripts of its own)
            kwargs.setdefault("widgets", {"memo": inputs.auto_textarea(), "footer": inputs.auto_textarea()})
        return super().get_form(request, obj, change=change, **kwargs)

    def get_readonly_fields(self, request: HttpRequest, obj: Invoice | None = None) -> Any:
        """Once finalised only the memo and the footer change (Stripe's "Edit the original invoice")."""
        found = (*super().get_readonly_fields(request, obj), "due_date", "status")  # set by the services only
        if obj is not None and not obj.is_draft:
            found += ("customer", "currency", "days_until_due")
        if obj is not None and obj.status in CLOSED:
            found += ("memo", "footer")
        return found

    def has_delete_permission(self, request: HttpRequest, obj: Invoice | None = None) -> bool:
        """Only a draft can be deleted; a finalised invoice is voided instead (it stays in the records)."""
        return (obj is None or obj.is_draft) and super().has_delete_permission(request, obj)

    def get_deleted_objects(self, objs: Any, request: HttpRequest) -> tuple[Any, Any, Any, Any]:
        """Django's delete confirmations (the record's and the list's "Delete selected") list a finalised invoice as
        protected and delete nothing: only drafts are deleted. (Without this they would say the person may not
        delete invoices, which isn't the reason.)"""
        deleted, counts, perms_needed, protected = super().get_deleted_objects(objs, request)
        finalised = [obj for obj in objs if not obj.is_draft]
        if finalised and self.has_delete_permission(request):
            perms_needed.discard(self.opts.verbose_name)
            protected = [*protected, *(self._protected_words(obj) for obj in finalised)]
        return deleted, counts, perms_needed, protected

    def _protected_words(self, invoice: Invoice) -> str:
        url = reverse(f"{self.admin_site.name}:showcase_invoice_change", args=(invoice.pk,))
        return format_html('{}: <a href="{}">{}</a> ({})', capfirst(self.opts.verbose_name), url, invoice,
                           _gettext("finalised: void it instead"))  # fmt: skip

    def get_formset_kwargs(self, request: HttpRequest, obj: Any, inline: Any, prefix: str) -> dict[str, Any]:
        kwargs: dict[str, Any] = super().get_formset_kwargs(request, obj, inline, prefix)
        if inline.model is InvoiceLine:
            currency = getattr(obj, "currency", None) or request.POST.get("currency") or Invoice._meta.get_field("currency").default
            kwargs["form_kwargs"] = {"currency": currency}
        return kwargs

    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: bool) -> None:
        super().save_related(request, form, formsets, change)
        invoices.recalculate_total(form.instance)

    # ------------------------------------------------------------------------------------------------ the editor
    def get_editor_disabled_reason(self, request: HttpRequest, obj: Invoice) -> str | None:
        if not obj.is_draft:
            return _gettext("A finalised invoice keeps its items: only its memo and footer can change.")
        return None

    def get_preview_tabs(self, request: HttpRequest, obj: Invoice | None) -> list[PreviewTab]:
        return [
            PreviewTab("pdf", _("PDF"), "showcase/invoice/preview_pdf.html"),
            PreviewTab("email", _("Email"), "showcase/invoice/preview_email.html"),
        ]

    def get_preview_context(self, request: HttpRequest, obj: Invoice, lines: list[InvoiceLine]) -> dict[str, Any]:
        from django.conf import settings  # noqa: PLC0415

        currency = obj.currency or "EUR"
        total = sum((line.amount for line in lines), ZERO)
        due = obj.due_date or invoices.due_date_if_finalised(obj)
        owed = max(total - (obj.amount_credited or ZERO) - (obj.amount_paid or ZERO), ZERO)
        return {
            "number": obj.number or _gettext("DRAFT"),
            "seller": str(getattr(settings, "SUPERAPP_SITE_NAME", "") or "Acme"),
            "customer": obj.customer if obj.customer_id else None,
            "issued": obj.finalized_at or timezone.now(),
            "due": due,
            "line_rows": [
                {"description": line.description or _gettext("Item"), "quantity": line.quantity or 0,
                 "unit": format_money(line.unit_amount or ZERO, currency), "amount": format_money(line.amount, currency)}
                for line in lines
            ],  # fmt: skip
            "subtotal": format_money(total, currency),
            "total": format_money(total, currency),
            "credited": format_money(obj.amount_credited, currency) if obj.amount_credited else "",
            "paid": format_money(obj.amount_paid, currency) if obj.amount_paid else "",
            "amount_due": format_money(owed, currency),
        }

    def get_editor_catalogue(self, request: HttpRequest, query: str) -> list[CatalogueItem]:
        prices = Price.objects.active().select_related("product").order_by("product__name", "amount")
        currency = request.GET.get("currency", "")
        if currency:
            prices = prices.filter(currency=currency)
        if query:
            prices = prices.filter(Q(product__name__icontains=query) | Q(nickname__icontains=query))
        return [
            CatalogueItem(price.product.name, str(price), {"description": price.product.name, "unit_amount": price.amount})
            for price in prices[:CATALOGUE_SIZE]
        ]

    def format_line_amount(self, request: HttpRequest, obj: Any, quantity: Decimal, price: Decimal) -> str:
        currency = getattr(obj, "currency", None) or request.POST.get("currency") or "EUR"
        return format_money(quantity * price, currency)

    def get_review_options(self, request: HttpRequest, obj: Invoice | None) -> list[ReviewOption]:
        if obj is not None and not obj.is_draft:
            return []
        email = obj.customer.email if obj is not None and obj.customer_id else ""
        return [
            ReviewOption("finalize", _("Finalise only"), _("Finalise"),
                         _("The invoice gets its number, and its PDF and payment page are made for you to share.")),
            ReviewOption("send", _("Finalise and send"), _("Finalise and send"),
                         _("The invoice is finalised and emailed to %(email)s with a link to pay.") % {"email": email}
                         if email else _("The invoice is finalised and emailed to the customer with a link to pay.")),
        ]  # fmt: skip

    def get_review_title(self, request: HttpRequest, obj: Invoice) -> str:
        return _gettext("Review %(amount)s invoice for %(customer)s") % {
            "amount": format_money(invoices.lines_total(obj), obj.currency), "customer": obj.customer,
        }  # fmt: skip

    def review_document(self, request: HttpRequest, obj: Invoice, mode: str, data: dict[str, Any]) -> None:
        invoices.finalize(obj.pk, send=mode == "send", request=request)

    def duplicate_object(self, request: HttpRequest, obj: Invoice) -> Invoice:
        return invoices.duplicate(obj, request=request)

    # ------------------------------------------------------------------------------------------------ actions
    def get_object_actions(self, request: HttpRequest, obj: Invoice) -> list[Any]:
        """By status, as Stripe's invoice page: a draft "Edit draft", "Send invoice" (the review, on "Finalise and
        send"), "Delete draft invoice"; an open one "Edit invoice" (memo and footer), "Send invoice", the status
        changes and "Issue a credit note"; a paid one "Edit invoice" disabled and the credit note; a void one only
        "More actions"."""
        from superapp.apps.admin_portal.ui.record_actions import ObjectAction, edit_url  # noqa: PLC0415

        actions = list(super().get_object_actions(request, obj))
        edits = {edit_url(self, obj), self.editor_url(obj)}
        edit = next((action for action in actions if action.url in edits), None)
        actions = [action for action in actions if action is not edit]
        if edit is not None and obj.status == InvoiceStatus.VOID:
            edit = None
        elif edit is not None and obj.status == InvoiceStatus.PAID:
            edit = replace(edit, disabled_reason=_("A paid invoice can't be edited."))
        elif edit is not None and not obj.is_draft:
            edit = replace(edit, description=_("Update the memo or the footer on this invoice."))
        first = [edit] if edit is not None else []
        if obj.is_draft:
            if self.has_change_permission(request, obj) and self.get_review_options(request, obj):
                review = self.ui_editor_url("review", obj.pk) + "?mode=send"
                first.append(ObjectAction(_("Send invoice"), review, container="dialog", size="lg", icon="mail"))
            actions = [replace(action, label=_("Delete draft invoice")) if action.danger else action
                       for action in actions]  # fmt: skip
        actions = first + actions
        if not self.has_change_permission(request, obj):
            return actions

        status_group = _("Change invoice status")
        if obj.status in invoices.PAYABLE:
            actions.append(self.wizard_action(request, obj, "status", _("Mark as paid"), group=status_group,
                                              icon="check_circle", answers={"mark__status": "paid"}))  # fmt: skip
            actions.append(self.wizard_action(request, obj, "status", _("Void invoice"), group=status_group,
                                              icon="cancel", answers={"mark__status": "void"}))  # fmt: skip
            if obj.status == InvoiceStatus.OPEN:
                actions.append(self.wizard_action(request, obj, "status", _("Mark uncollectible"), group=status_group,
                                                  icon="report", answers={"mark__status": "uncollectible"}))  # fmt: skip
        if obj.status in invoices.CREDITABLE:
            url = reverse("admin:showcase_invoice_credit_note", args=(obj.pk,))
            actions.append(ObjectAction(_("Issue a credit note"), url, group=_("Issue credit"), icon="receipt_long"))
        return actions

    def get_urls(self) -> list[Any]:
        from ..views.credit_note import credit_note_view  # noqa: PLC0415

        def view(request: HttpRequest, object_id: str) -> HttpResponse:
            return credit_note_view(self, request, object_id)

        view.model_admin = self  # type: ignore[attr-defined]
        own = [path("<path:object_id>/credit-note/", self.admin_site.admin_view(view), name="showcase_invoice_credit_note")]
        return own + super().get_urls()

    def has_send_invoice_permission(self, request: HttpRequest, object_id: Any = None) -> bool:
        if not self.has_change_permission(request):
            return False
        if object_id is None:
            return True
        found = self.get_object(request, str(object_id))
        return found is not None and found.status == InvoiceStatus.OPEN

    @action(description=_("Send invoice"), icon="mail", permissions=["send_invoice"])
    def send_invoice(self, request: HttpRequest, object_id: str) -> HttpResponse:
        try:
            invoices.send(int(object_id), request=request)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            messages.success(request, _("Invoice sent"))
        return HttpResponseRedirect(reverse("admin:showcase_invoice_change", args=(object_id,)))

