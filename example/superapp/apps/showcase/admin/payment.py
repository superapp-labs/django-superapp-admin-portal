"""Payments: the list Stripe opens on (view tabs, the Filter popover, the amount first) and a record page like
Stripe's payment (its "Payment detail" screen): the timeline with notes first, the payment breakdown, the details
and customer in the rail, the description edited in place, actions that follow the payment's state (Refund when it
can be refunded, Capture / Cancel while it is uncaptured), the refund and cancel dialogs. Payments aren't edited as a
whole there: "Edit payment" waits in "More actions"."""

from __future__ import annotations

from decimal import Decimal
from functools import partial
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
from superapp.apps.admin_portal.ui.pages import Action, DetailRow
from superapp.apps.admin_portal.ui.record import BreakdownRow, DetailSection, breakdown_card, time_html
from superapp.apps.admin_portal.ui.record_actions import ObjectAction
from superapp.apps.admin_portal.ui.timeline import TimelineEntry

from ..forms.payment import CancelPaymentForm, CreatePaymentForm, RefundForm
from ..models import Payment, PaymentStatus
from ..resources import PaymentResource
from ..services import payments
from ..services.dates import short_datetime
from ..services.money import format_money
from ..statuses import PAYMENT_LABELS, tone_of
from .display import TRANSACTIONS, id_cell, money_cell


@admin.register(Payment, site=superapp_admin_site)
class PaymentAdmin(SuperAppModelAdmin):
    ui_create_description = _("Charge a customer once")  # the Create menu's line
    show_full_result_count = False  # lists count once (DESIGN_SYSTEM.md §19)
    # Stripe's Transactions columns: wider than most screens, so the table scrolls sideways under its frame.
    list_display = (
        "amount_cell", "status_badge", "method_cell", "description_cell", "customer_name", "customer_email",
        "date_cell", "fee_cell", "net_column", "refunded_cell", "public_id_cell", "statement_descriptor_cell",
    )  # fmt: skip
    default_hidden_columns = ("refunded_cell", "statement_descriptor_cell")
    list_filter = ("created", "amount", "status", "method", "customer", "currency")
    search_fields = ("public_id", "description", "customer__email", "customer__name", "last4")
    list_select_related = ("customer",)
    list_per_page = 25
    resource_classes = [PaymentResource]

    ui_section = TRANSACTIONS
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
    ui_activity_title = _("Timeline")
    ui_notes = True
    ui_edit_action = "menu"
    ui_events = False  # edits are in the timeline, as on Stripe
    ui_details_shown = 7
    ui_eyebrow_icon = "card"

    readonly_fields = ("public_id", "net_cell", "fee", "amount_refunded", "payout", "created")
    # The page shows these its own way (the breakdown, the rail): in the edit form only.
    fieldsets = (
        (_("Payment"), {"fields": ("customer", "amount", "currency", "status", "description"),
                        "classes": ("ui-form-only",)}),
        (_("Payment method"), {"fields": ("method", "card_brand", "last4"), "classes": ("ui-form-only",)}),
        (_("Outcome"), {"fields": ("failure_reason", "fee", "amount_refunded", "net_cell", "payout"),
                        "classes": ("ui-form-only",)}),
    )  # fmt: skip

    def get_ui_callout(self, request: HttpRequest) -> dict[str, Any] | None:
        """Stripe's tip above its payments: recurring billing without code, for whoever may create subscriptions."""
        if not request.user.has_perm("showcase.add_subscription"):
            return None
        start = Action(_("Create subscription"), href=reverse("admin:showcase_subscription_add"), variant="link")
        return {"icon": "bulb", "text": _("Set up recurring subscriptions from the dashboard without any code."),
                "action": start, "dismiss": "showcase-subscriptions"}  # fmt: skip

    # ---------------------------------------------------------------- columns
    @display(description=_("Amount"), ordering="amount")
    def amount_cell(self, obj: Payment) -> str:
        return money_cell(obj.amount, obj.currency)

    @display(description=_("Status"), ordering="status", label=PAYMENT_LABELS)
    def status_badge(self, obj: Payment) -> tuple[str, str]:
        return obj.status, obj.get_status_display()

    @display(description=_("Description"))
    def description_cell(self, obj: Payment) -> str:
        return obj.description

    @display(description=_("Customer name"), ordering="customer__name")
    def customer_name(self, obj: Payment) -> str:
        return obj.customer.name

    @display(description=_("Customer email"), ordering="customer__email")
    def customer_email(self, obj: Payment) -> str:
        return obj.customer.email

    @display(description=_("Date"), ordering="created")
    def date_cell(self, obj: Payment) -> Any:
        return obj.created

    @display(description=_("Payment method"), ordering="method")
    def method_cell(self, obj: Payment) -> str:
        if obj.last4:
            return f"{obj.get_card_brand_display()} •••• {obj.last4}"
        return obj.get_method_display()

    @display(description=_("Payment ID"), ordering="public_id")
    def public_id_cell(self, obj: Payment) -> str:
        return id_cell(obj.public_id)

    @display(description=_("Fee"), ordering="fee", formatting="price")
    def fee_cell(self, obj: Payment) -> str:
        return format_money(obj.fee, obj.currency)

    @display(description=_("Net"), formatting="price")
    def net_column(self, obj: Payment) -> str:
        return format_money(obj.net, obj.currency)

    @display(description=_("Refunded"), ordering="amount_refunded", formatting="price")
    def refunded_cell(self, obj: Payment) -> str:
        return format_money(obj.amount_refunded, obj.currency) if obj.amount_refunded else ""

    @display(description=_("Statement descriptor"))
    def statement_descriptor_cell(self, obj: Payment) -> str:
        return statement_descriptor()

    @display(description=_("Net"))
    def net_cell(self, obj: Payment) -> str:
        return format_money(obj.net, obj.currency, code=True)

    # ---------------------------------------------------------------- record page
    def get_ui_detail_title(self, request: HttpRequest, obj: Payment) -> Any:
        return format_html('{} <span class="el-title-unit">{}</span>', format_money(obj.amount, obj.currency),
                           obj.currency)  # fmt: skip

    def get_ui_detail_badges(self, request: HttpRequest, obj: Payment) -> list[tuple[Any, ...]]:
        badges: list[tuple[Any, ...]] = [(tone_of("payment", obj.status), obj.get_status_display(),
                                          STATUS_ICONS.get(obj.status, ""))]  # fmt: skip
        if obj.status == PaymentStatus.SUCCEEDED and obj.amount_refunded:
            badges.append(("neutral", _("Partial refund")))
        return badges

    def get_ui_detail_facts(self, request: HttpRequest, obj: Payment) -> list[DetailRow]:
        customer_url = reverse("admin:showcase_customer_change", args=(obj.customer_id,))
        charged = format_html('{} <a class="el-link" href="{}">{}</a>', _("Charged to"), customer_url, obj.customer)
        return [DetailRow(_("Customer"), charged)]

    def get_ui_details(self, request: HttpRequest, obj: Payment) -> list[DetailRow]:
        """As Stripe's: the ID, how it was paid, the description (edited in its own dialog), the statement
        descriptor, when it last changed, the risk, where it came from."""
        last = _last_event(obj)
        disputed = obj.status == PaymentStatus.DISPUTED
        return [
            DetailRow(_("Payment ID"), obj.public_id, mono=True, copy=True, icon="card"),
            DetailRow(_("Payment method"), payment_method_html(obj)),
            DetailRow(_("Description"), obj.description or None, edit=self.ui_field_edit_url(request, obj, "description")),
            DetailRow(_("Statement descriptor"), statement_descriptor()),
            DetailRow(_("Last updated"), time_html(last or obj.created)),
            DetailRow(_("Risk evaluation"), _("Elevated") if disputed else _("Normal"),
                      icon="shield" if disputed else "shieldcheck"),  # fmt: skip
            DetailRow(_("Source"), _("Manually entered from Dashboard") if _added_here(obj) else _("API")),
        ]

    def get_ui_detail_sections(self, request: HttpRequest, obj: Payment) -> list[DetailSection]:
        customer = obj.customer
        url = reverse("admin:showcase_customer_change", args=(customer.pk,))
        return [DetailSection(str(_("Customer")), [
            DetailRow(_("ID"), customer.public_id, mono=True, href=url),
            DetailRow(_("Name"), customer.name or None),
            DetailRow(_("Email"), customer.email or None, copy=bool(customer.email)),
        ])]  # fmt: skip

    def get_ui_cards(self, request: HttpRequest, obj: Payment) -> list[Any]:
        return [breakdown_card(str(_("Payment breakdown")), payment_breakdown(obj))]

    def get_ui_timeline(self, request: HttpRequest, obj: Payment) -> list[TimelineEntry]:
        """The audit trail's entries (refunds, captures, cancels, edits) and the notes, with the payment's own start
        and outcome (seeded payments have no entries): "Payment started", then "Payment succeeded" / "failed" / ...."""
        entries = [_with_icon(entry) for entry in super().get_ui_timeline(request, obj) if entry.kind != "created"]
        entries += payment_lifecycle(obj)
        entries.sort(key=lambda entry: entry.at, reverse=True)
        return entries

    def get_object_actions(self, request: HttpRequest, obj: Payment) -> list[ObjectAction]:
        """Refund when it can be refunded; Capture and Cancel while it is uncaptured; then Edit, history, Delete."""
        actions = []
        if self.has_change_permission(request, obj):
            if obj.can_refund:
                actions.append(ObjectAction(_("Refund"), self._url("refund", obj), container="dialog",
                                            icon="undo", shortcut="R"))  # fmt: skip
            elif obj.status == PaymentStatus.DISPUTED:
                actions.append(ObjectAction(_("Refund"), "", icon="undo",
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


# The status badge's icon after its word (DESIGN_SYSTEM.md §9 Badge).
STATUS_ICONS = {
    PaymentStatus.SUCCEEDED: "check", PaymentStatus.FAILED: "x", PaymentStatus.PENDING: "clock",
    PaymentStatus.UNCAPTURED: "clock", PaymentStatus.REFUNDED: "undo",
}  # fmt: skip
# The card brand's short mark (a neutral chip: no brand assets).
BRAND_MARKS = {"visa": "VISA", "mastercard": "MC", "amex": "AMEX"}
# Audit actions drawn with their own icon in the timeline.
EVENT_ICONS = {"Payment refunded": "undo", "Payment captured": "check", "Payment canceled": "x"}


def payment_lifecycle(payment: Payment) -> list[TimelineEntry]:
    """A payment's start and outcome from its own fields (the audit trail has the rest)."""
    from datetime import timedelta  # noqa: PLC0415

    started = TimelineEntry(payment.created, str(_("Payment started")), "event", icon="card")
    outcome_at = payment.created + timedelta(seconds=1)
    outcomes = {
        PaymentStatus.SUCCEEDED: (_("Payment succeeded"), "neutral", "", "check"),
        PaymentStatus.REFUNDED: (_("Payment succeeded"), "neutral", "", "check"),
        PaymentStatus.DISPUTED: (_("Payment succeeded"), "neutral", "", "check"),
        PaymentStatus.FAILED: (_("Payment failed"), "bad", payment.get_failure_reason_display(), "x"),
        PaymentStatus.UNCAPTURED: (_("Payment authorized"), "warn", _("Capture it to collect the money."), "clock"),
    }
    if payment.status not in outcomes:
        return [started]
    title, tone, body, icon = outcomes[payment.status]
    return [started, TimelineEntry(outcome_at, str(title), "event", body=str(body), tone=tone, icon=icon)]


def _with_icon(entry: TimelineEntry) -> TimelineEntry:
    from dataclasses import replace  # noqa: PLC0415

    icon = EVENT_ICONS.get(str(entry.title), "")
    return replace(entry, icon=icon, tone="neutral") if icon and entry.tone == "ok" else entry


def payment_method_html(payment: Payment) -> Any:
    """"VISA •••• 0722" (the brand as a neutral chip), else the method's name ("SEPA Direct Debit")."""
    if payment.last4:
        mark = BRAND_MARKS.get(payment.card_brand, payment.get_card_brand_display() or _("Card"))
        return format_html('<span class="el-brand-mark">{}</span>•••• {}', mark, payment.last4)
    return payment.get_method_display()


def payment_breakdown(payment: Payment) -> list[BreakdownRow]:
    """Stripe's "Payment breakdown": the amount, the processing fees, the refunded amount (its refunds when opened),
    the net amount."""
    money = partial(format_money, currency=payment.currency, code=True)
    refunds = tuple(
        (f"{_('Refund')} · {short_datetime(event.at)}", f"−{money(Decimal(event.details.get('amount') or 0))}")
        for event in _refund_events(payment)
    )
    refunded = payment.amount_refunded
    return [
        BreakdownRow(str(_("Payment amount")), money(payment.amount)),
        BreakdownRow(str(_("Processing fees")), f"−{money(payment.fee)}" if payment.fee else money(payment.fee),
                     info=str(_("What the payment provider kept for processing this payment. It isn't returned on "
                                "a refund."))),  # fmt: skip
        BreakdownRow(str(_("Refunded amount")), f"−{money(refunded)}" if refunded else money(refunded), children=refunds),
        BreakdownRow(str(_("Net amount")), money(payment.net), total=True),
    ]


def statement_descriptor() -> str:
    """What the customer's statement says: the site's name in capitals, at most 22 characters (as card networks
    allow)."""
    from django.conf import settings  # noqa: PLC0415

    return str(getattr(settings, "SUPERAPP_SITE_NAME", "") or "").upper()[:22]


def _payment_events(payment: Payment) -> Any:
    from superapp.apps.admin_portal.audit.models import AuditEvent  # noqa: PLC0415

    return AuditEvent.objects.filter(object_type=payment._meta.label_lower, object_id=str(payment.pk))


def _refund_events(payment: Payment) -> list[Any]:
    return list(_payment_events(payment).filter(action="showcase.payment_refunded").order_by("at"))


def _last_event(payment: Payment) -> Any:
    return _payment_events(payment).order_by("-at").values_list("at", flat=True).first()


def _added_here(payment: Payment) -> bool:
    """Whether someone created it in this admin (its history begins with "Added")."""
    from django.contrib.admin.models import ADDITION, LogEntry  # noqa: PLC0415
    from django.contrib.contenttypes.models import ContentType  # noqa: PLC0415

    kind = ContentType.objects.get_for_model(payment)
    return LogEntry.objects.filter(content_type=kind, object_id=str(payment.pk), action_flag=ADDITION).exists()
