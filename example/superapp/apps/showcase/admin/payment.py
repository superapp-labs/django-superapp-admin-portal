"""Payments: the list Stripe opens on (count cards, chips, the amount first), the refund dialog and capture."""

from __future__ import annotations

from typing import Any

from django.contrib import admin, messages
from django.contrib.admin import DateFieldListFilter
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from unfold.decorators import action, display
from unfold.enums import ActionVariant

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.admin import confirm_dialog
from superapp.apps.admin_portal.ui.pages import DetailRow, QuickFilter

from ..forms.payment import CreatePaymentForm, RefundForm
from ..models import Payment, PaymentStatus
from ..resources import PaymentResource
from ..services import payments
from ..services.dates import short_datetime
from ..services.money import format_money
from ..statuses import PAYMENT_LABELS, tone_of
from .display import id_cell, money_cell, muted_cell


@admin.register(Payment, site=superapp_admin_site)
class PaymentAdmin(SuperAppModelAdmin):
    ui_create_description = _("Charge a customer once")  # the Create menu's line
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    list_display = (
        "amount_cell", "status_badge", "description_cell", "customer_email", "method_cell", "created",
        "public_id_cell", "fee_cell", "currency",
    )  # fmt: skip
    default_hidden_columns = ("public_id_cell", "fee_cell", "currency")
    list_filter = ("status", "method", ("created", DateFieldListFilter), "currency")
    search_fields = ("public_id", "description", "customer__email", "customer__name", "last4")
    list_select_related = ("customer",)
    list_per_page = 25
    resource_classes = [PaymentResource]

    ui_summary = _("Every charge your customers made, newest first.")
    ui_add_label = _("Create payment")
    ui_add_form = CreatePaymentForm
    ui_quick_filters = (
        QuickFilter("succeeded", _("Succeeded"), q=Q(status=PaymentStatus.SUCCEEDED)),
        QuickFilter("refunded", _("Refunded"), q=Q(status=PaymentStatus.REFUNDED)),
        QuickFilter("uncaptured", _("Uncaptured"), q=Q(status=PaymentStatus.UNCAPTURED)),
        QuickFilter("failed", _("Failed"), q=Q(status=PaymentStatus.FAILED)),
        QuickFilter("disputed", _("Disputed"), q=Q(status=PaymentStatus.DISPUTED), more=True),
    )
    empty_state = _("No payments yet.")

    actions_row = ["refund_payment"]
    actions_detail = ["capture_payment", "refund_payment"]

    readonly_fields = ("public_id", "net_cell", "fee", "amount_refunded", "payout", "created")
    fieldsets = (
        (_("Payment"), {"fields": ("customer", "amount", "currency", "status", "description")}),
        (_("Payment method"), {"fields": ("method", "card_brand", "last4")}),
        (_("Outcome"), {"fields": ("failure_reason", "fee", "amount_refunded", "net_cell", "payout")}),
        (_("Details"), {"fields": ("public_id", "created"), "classes": ("ui-aside",)}),
    )

    # ---------------------------------------------------------------- columns
    @display(description=_("Amount"), ordering="amount")
    def amount_cell(self, obj: Payment) -> str:
        return money_cell(obj.amount, obj.currency)

    @display(description=_("Status"), ordering="status", label=PAYMENT_LABELS)
    def status_badge(self, obj: Payment) -> tuple[str, str]:
        return obj.status, obj.get_status_display()

    @display(description=_("Description"))
    def description_cell(self, obj: Payment) -> str:
        return muted_cell(obj.description)

    @display(description=_("Customer"), ordering="customer__email")
    def customer_email(self, obj: Payment) -> str:
        return obj.customer.email

    @display(description=_("Payment method"), ordering="method")
    def method_cell(self, obj: Payment) -> str:
        if obj.last4:
            return f"{obj.get_card_brand_display()} •••• {obj.last4}"
        return obj.get_method_display()

    @display(description=_("ID"), ordering="public_id")
    def public_id_cell(self, obj: Payment) -> str:
        return id_cell(obj.public_id)

    @display(description=_("Fee"), ordering="fee")
    def fee_cell(self, obj: Payment) -> str:
        return format_money(obj.fee, obj.currency)

    @display(description=_("Net"))
    def net_cell(self, obj: Payment) -> str:
        return format_money(obj.net, obj.currency, code=True)

    # ---------------------------------------------------------------- record page
    def get_ui_detail_title(self, request: HttpRequest, obj: Payment) -> str:
        return format_money(obj.amount, obj.currency, code=True)

    def get_ui_detail_badges(self, request: HttpRequest, obj: Payment) -> list[tuple[str, Any]]:
        return [(tone_of("payment", obj.status), obj.get_status_display())]

    def get_ui_detail_summary(self, request: HttpRequest, obj: Payment) -> str:
        return _("From %(customer)s on %(when)s.") % {"customer": obj.customer, "when": short_datetime(obj.created)}

    def get_ui_details(self, request: HttpRequest, obj: Payment) -> list[DetailRow]:
        customer_url = reverse("admin:showcase_customer_change", args=(obj.customer_id,))
        return [
            DetailRow(_("ID"), obj.public_id, mono=True, copy=True),
            DetailRow(_("Customer"), obj.customer.email, href=customer_url),
            DetailRow(_("Net"), format_money(obj.net, obj.currency, code=True)),
        ]

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("customer", "payout")

    # ---------------------------------------------------------------- actions
    @action(
        description=_("Refund payment"),
        icon="undo",
        permissions=["change"],
        variant=ActionVariant.DANGER,
        dialog=confirm_dialog(
            _("Refund payment?"),
            _("Refund payment"),
            form_class=RefundForm,
            danger=True,
            icon="undo",
        ),
    )
    def refund_payment(self, request: HttpRequest, form: RefundForm, object_id: str) -> HttpResponse:
        try:
            payments.refund(int(object_id), request=request)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            messages.success(request, _("Payment refunded"))
        return HttpResponseRedirect(reverse("admin:showcase_payment_change", args=(object_id,)))

    @action(description=_("Capture payment"), icon="check", permissions=["change"])
    def capture_payment(self, request: HttpRequest, object_id: str) -> HttpResponse:
        try:
            payments.capture(int(object_id), request=request)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            messages.success(request, _("Payment captured"))
        return HttpResponseRedirect(reverse("admin:showcase_payment_change", args=(object_id,)))
