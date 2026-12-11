"""Payments: create, refund (all or part), capture and cancel. The admin's actions and forms only call these."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.audit import record

from ..models import Customer, Payment, PaymentMethod, PaymentStatus
from .money import format_money
from .notifications import tell_team

CARD_FEE_RATE = Decimal("0.015")
CARD_FEE_FIXED = Decimal("0.25")


def fee_for(amount: Decimal, method: str) -> Decimal:
    """The processing fee: 1.5 % + €0.25 for cards and PayPal, €0.35 flat for SEPA and transfers."""
    if method in (PaymentMethod.CARD, PaymentMethod.PAYPAL):
        return (amount * CARD_FEE_RATE + CARD_FEE_FIXED).quantize(Decimal("0.01"))
    return Decimal("0.35")


def payment_link(payment: Payment) -> str:
    return reverse("admin:showcase_payment_change", args=(payment.pk,))


@transaction.atomic
def create_payment(
    *, customer: Customer, amount: Decimal, currency: str, method: str, description: str = "", request: Any = None
) -> Payment:
    """A payment taken by hand (a phone order): succeeded at once, with its fee."""
    payment = Payment(
        customer=customer,
        amount=amount,
        currency=currency,
        method=method,
        description=description,
        status=PaymentStatus.SUCCEEDED,
        fee=fee_for(amount, method),
    )
    payment.full_clean()
    payment.save()
    return payment


REFUND_REASONS = {
    "requested_by_customer": _("Requested by customer"),
    "duplicate": _("Duplicate"),
    "fraudulent": _("Fraudulent"),
    "other": _("Other"),
}
CANCEL_REASONS = {
    "requested_by_customer": _("Requested by customer"),
    "duplicate": _("Duplicate"),
    "fraudulent": _("Fraudulent"),
    "abandoned": _("Abandoned"),
    "other": _("Other"),
}


def _why(reasons: dict[str, Any], reason: str, note: str) -> str:
    return str(note) if reason == "other" and note else str(reasons.get(reason, reason))


def refund(
    payment_id: int,
    *,
    amount: Decimal | None = None,
    reason: str = "requested_by_customer",
    note: str = "",
    request: Any = None,
) -> Payment:
    """Refund ``amount`` (default: all that is left); ValidationError when the payment can't be refunded or the amount
    is more than what is left. The payment is "Refunded" once nothing is left."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related("customer").get(pk=payment_id)
        if not payment.can_refund:
            raise ValidationError(_("Only succeeded or disputed payments can be refunded."))
        left = payment.amount - payment.amount_refunded
        refunded = left if amount is None else amount
        if refunded <= 0 or refunded > left:
            raise ValidationError(
                _("Refund up to %(left)s.") % {"left": format_money(left, payment.currency, code=True)}
            )
        payment.amount_refunded += refunded
        if payment.amount_refunded >= payment.amount:
            payment.status = PaymentStatus.REFUNDED
        payment.save(update_fields=["amount_refunded", "status"])
        summary = f"{format_money(refunded, payment.currency, code=True)} · {_why(REFUND_REASONS, reason, note)}"
        record(
            "showcase.payment_refunded",
            request=request,
            obj=payment,
            details={"amount": str(refunded), "currency": payment.currency, "reason": reason, "summary": summary},
        )
    tell_team(
        _("Payment refunded"),
        body=_("%(amount)s to %(customer)s.")
        % {"amount": format_money(refunded, payment.currency, code=True), "customer": payment.customer},
        level="success",
        link=payment_link(payment),
    )
    return payment


def capture(payment_id: int, *, request: Any = None) -> Payment:
    """Capture an authorised (uncaptured) payment."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if not payment.can_capture:
            raise ValidationError(_("Only uncaptured payments can be captured."))
        payment.status = PaymentStatus.SUCCEEDED
        payment.save(update_fields=["status"])
        record("showcase.payment_captured", request=request, obj=payment,
               details={"summary": format_money(payment.amount, payment.currency, code=True)})  # fmt: skip
    return payment


def cancel(payment_id: int, *, reason: str, note: str = "", request: Any = None) -> Payment:
    """Cancel an uncaptured payment (the hold on the customer's card is released; nothing was charged)."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if not payment.can_capture:
            raise ValidationError(_("Only uncaptured payments can be canceled."))
        payment.status = PaymentStatus.CANCELED
        payment.save(update_fields=["status"])
        record("showcase.payment_canceled", request=request, obj=payment,
               details={"reason": reason, "summary": _why(CANCEL_REASONS, reason, note)})  # fmt: skip
    return payment


def report_failure(payment: Payment) -> None:
    """A payment failed: the team is told (action required when the customer must fix their card)."""
    tell_team(
        _("Payment failed"),
        body=_("%(amount)s from %(customer)s: %(reason)s")
        % {
            "amount": format_money(payment.amount, payment.currency, code=True),
            "customer": payment.customer,
            "reason": payment.get_failure_reason_display() or _("no reason given"),
        },
        kind="action_required",
        level="critical",
        link=payment_link(payment),
    )
