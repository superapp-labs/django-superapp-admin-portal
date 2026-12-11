"""Payments: the list Stripe opens on (view tabs, the Filter popover, the amount first) and a record page like
Stripe's: the timeline first, actions that follow the payment's state (Refund when it can be refunded, Capture /
Cancel while it is uncaptured), the refund and cancel dialogs."""

from __future__ import annotations

from typing import Any

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.decorators import action, display

from superapp.apps.admin_portal.admin import SuperAppModelAdmin
from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui import record_views
from superapp.apps.admin_portal.ui.pages import DetailRow
from superapp.apps.admin_portal.ui.record import time_html
from superapp.apps.admin_portal.ui.record_actions import ObjectAction
from superapp.apps.admin_portal.ui.timeline import TimelineEntry

from ..forms.payment import CancelPaymentForm, CreatePaymentForm, RefundForm
from ..models import Payment, PaymentStatus
from ..resources import PaymentResource
from ..services import payments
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
    list_filter = ("created", "amount", "status", "method", "customer", "currency")
    search_fields = ("public_id", "description", "customer__email", "customer__name", "last4")
    list_select_related = ("customer",)
    list_per_page = 25
    resource_classes = [PaymentResource]

    ui_summary = _("Every charge your customers made, newest first.")
    ui_add_label = _("Create payment")
    ui_add_form = CreatePaymentForm
    ui_views = (
        (_("All"), {}),
        (_("Succeeded"), {"status__exact": PaymentStatus.SUCCEEDED}, {"key": "succeeded"}),
        (_("Refunded"), {"status__exact": PaymentStatus.REFUNDED}, {"key": "refunded"}),
        (_("Uncaptured"), {"status__exact": PaymentStatus.UNCAPTURED}, {"key": "uncaptured"}),
        (_("Failed"), {"status__exact": PaymentStatus.FAILED}, {"key": "failed"}),
        (_("Disputed"), {"status__exact": PaymentStatus.DISPUTED}, {"key": "disputed", "more": True}),
    )
    ui_export_date_field = "created"
    empty_state = _("No payments yet.")

    actions_hidden = ["capture_payment"]
    ui_activity_first = True

    readonly_fields = ("public_id", "net_cell", "fee", "amount_refunded", "payout", "created")
    fieldsets = (
        (_("Payment"), {"fields": ("customer", "amount", "currency", "status", "description")}),
        (_("Payment method"), {"fields": ("method", "card_brand", "last4")}),
        (_("Outcome"), {"fields": ("failure_reason", "fee", "amount_refunded", "net_cell", "payout")}),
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
    def get_ui_detail_title(self, request: HttpRequest, obj: Payment) -> Any:
        return format_html('{} <span class="el-title-unit">{}</span>', format_money(obj.amount, obj.currency),
                           obj.currency)  # fmt: skip

    def get_ui_detail_badges(self, request: HttpRequest, obj: Payment) -> list[tuple[str, Any]]:
        badges = [(tone_of("payment", obj.status), obj.get_status_display())]
        if obj.status == PaymentStatus.SUCCEEDED and obj.amount_refunded:
            badges.append(("neutral", _("Partial refund")))
        return badges

    def get_ui_detail_facts(self, request: HttpRequest, obj: Payment) -> list[DetailRow]:
        customer_url = reverse("admin:showcase_customer_change", args=(obj.customer_id,))
        charged = format_html('{} <a class="el-link" href="{}">{}</a>', _("Charged to"), customer_url, obj.customer)
        return [DetailRow(_("Customer"), charged), DetailRow(_("ID"), obj.public_id, mono=True, copy=True)]

    def get_ui_key_facts(self, request: HttpRequest, obj: Payment) -> list[DetailRow]:
        return [
            DetailRow(_("Date"), time_html(obj.created)),
            DetailRow(_("Payment method"), self.method_cell(obj)),
            DetailRow(_("Fee"), format_money(obj.fee, obj.currency)),
            DetailRow(_("Net"), format_money(obj.net, obj.currency, code=True)),
        ]

    def get_ui_details(self, request: HttpRequest, obj: Payment) -> list[DetailRow]:
        customer_url = reverse("admin:showcase_customer_change", args=(obj.customer_id,))
        return [
            DetailRow(_("ID"), obj.public_id, mono=True, copy=True),
            DetailRow(_("Customer"), obj.customer.email, href=customer_url),
            DetailRow(_("Description"), obj.description or None),
            DetailRow(_("Refunded"), format_money(obj.amount_refunded, obj.currency) if obj.amount_refunded else None),
        ]

    def get_ui_timeline(self, request: HttpRequest, obj: Payment) -> list[TimelineEntry]:
        """The audit trail's entries (refunds, captures, cancels, edits), with the payment's own start and outcome
        (seeded payments have no entries): "Payment started", then "Payment succeeded" / "failed" / ...."""
        entries = [entry for entry in super().get_ui_timeline(request, obj) if entry.kind != "created"]
        entries += payment_lifecycle(obj)
        entries.sort(key=lambda entry: entry.at, reverse=True)
        return entries

    def get_object_actions(self, request: HttpRequest, obj: Payment) -> list[ObjectAction]:
        """Refund when it can be refunded; Capture and Cancel while it is uncaptured; then Edit, history, Delete."""
        actions = []
        if self.has_change_permission(request, obj):
            if obj.can_refund:
                actions.append(ObjectAction(_("Refund payment"), self._url("refund", obj), container="dialog",
                                            icon="undo", shortcut="R"))  # fmt: skip
            elif obj.status == PaymentStatus.DISPUTED:
                actions.append(ObjectAction(_("Refund payment"), "", icon="undo",
                                            disabled_reason=_("Everything was refunded already.")))  # fmt: skip
            if obj.can_capture:
                capture = reverse("admin:showcase_payment_capture_payment", args=(obj.pk,))
                actions.append(ObjectAction(_("Capture payment"), capture, kind="primary", container="post",
                                            icon="check"))  # fmt: skip
                actions.append(ObjectAction(_("Cancel payment"), self._url("cancel", obj), container="dialog",
                                            icon="x"))  # fmt: skip
        return actions + super().get_object_actions(request, obj)

    def get_queryset(self, request: HttpRequest) -> Any:
        return super().get_queryset(request).select_related("customer", "payout")

    # ---------------------------------------------------------------- dialogs
    def get_urls(self) -> list[Any]:
        own = [
            path("<path:object_id>/refund/", self.admin_site.admin_view(self.refund_view),
                 name="showcase_payment_refund"),
            path("<path:object_id>/cancel/", self.admin_site.admin_view(self.cancel_view),
                 name="showcase_payment_cancel"),
        ]  # fmt: skip
        return own + super().get_urls()

    def _url(self, name: str, obj: Payment) -> str:
        return reverse(f"admin:showcase_payment_{name}", args=(obj.pk,))

    def refund_view(self, request: HttpRequest, object_id: str) -> HttpResponse:
        """"Refund payment": how much (all that is left, by default) and why; "Other" needs a note."""
        notice = _(
            "Refunds take 5–10 days to reach your customer's statement. The processing fee isn't returned."
        )
        return self._dialog(request, object_id, "refund", RefundForm, _("Refund payment"), _("Refund"), notice,
                            allowed=lambda payment: payment.can_refund, toast=_("Payment refunded"))  # fmt: skip

    def cancel_view(self, request: HttpRequest, object_id: str) -> HttpResponse:
        """"Cancel payment": the hold on the customer's card is released; nothing was charged."""
        notice = _("The hold on the customer's card is released and nothing is charged. This can't be undone.")
        return self._dialog(request, object_id, "cancel", CancelPaymentForm, _("Cancel payment?"), _("Cancel payment"),
                            notice, allowed=lambda payment: payment.can_capture, toast=_("Payment canceled"),
                            danger=True)  # fmt: skip

    def _dialog(  # noqa: PLR0913 - one dialog's words
        self, request: HttpRequest, object_id: str, name: str, form_class: Any, title: Any, submit: Any, notice: Any, *,
        allowed: Any, toast: Any, danger: bool = False,
    ) -> HttpResponse:  # fmt: skip
        """A small dialog of the payment's (record_views.dialog_response): its form, saved by the form's service."""
        payment = record_views.record_or_404(self, request, object_id)
        if not self.has_change_permission(request, payment) or not allowed(payment):
            raise PermissionDenied
        form = form_class(request.POST or None, payment=payment)
        if request.method == "POST" and form.is_valid():
            try:
                form.save(request)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                return record_views.saved_response(self, request, payment, toast=str(toast))
        context = {
            **self.admin_site.each_context(request),
            "title": title,
            "notice": notice,
            "form": form,
            "url": self._url(name, payment),
            "cancel": reverse("admin:showcase_payment_change", args=(payment.pk,)),
            "submit": submit,
            "danger": danger,
            "opts": self.opts,
            "original": payment,
        }
        return record_views.dialog_response(request, context)

    # ---------------------------------------------------------------- actions
    @action(description=_("Capture payment"), icon="check", permissions=["change"])
    def capture_payment(self, request: HttpRequest, object_id: str) -> HttpResponse:
        try:
            payments.capture(int(object_id), request=request)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        return HttpResponseRedirect(reverse("admin:showcase_payment_change", args=(object_id,)))


def payment_lifecycle(payment: Payment) -> list[TimelineEntry]:
    """A payment's start and outcome from its own fields (the audit trail has the rest)."""
    from datetime import timedelta  # noqa: PLC0415

    started = TimelineEntry(payment.created, str(_("Payment started")), "event")
    outcome_at = payment.created + timedelta(seconds=1)
    outcomes = {
        PaymentStatus.SUCCEEDED: (_("Payment succeeded"), "ok", ""),
        PaymentStatus.REFUNDED: (_("Payment succeeded"), "ok", ""),
        PaymentStatus.DISPUTED: (_("Payment succeeded"), "ok", ""),
        PaymentStatus.FAILED: (_("Payment failed"), "bad", payment.get_failure_reason_display()),
        PaymentStatus.UNCAPTURED: (_("Payment authorized"), "warn", _("Capture it to collect the money.")),
    }
    if payment.status not in outcomes:
        return [started]
    title, tone, body = outcomes[payment.status]
    return [started, TimelineEntry(outcome_at, str(title), "event", body=str(body), tone=tone)]
