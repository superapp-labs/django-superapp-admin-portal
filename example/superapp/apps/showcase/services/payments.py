"""Payments: create, refund and capture. The admin's actions and forms only call these."""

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


def refund(payment_id: int, *, request: Any = None) -> Payment:
    """Refund the whole remaining amount; ValidationError when the payment can't be refunded."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related("customer").get(pk=payment_id)
        if not payment.can_refund:
            raise ValidationError(_("Only succeeded or disputed payments can be refunded."))
        refunded = payment.amount - payment.amount_refunded
        payment.amount_refunded = payment.amount
        payment.status = PaymentStatus.REFUNDED
        payment.save(update_fields=["amount_refunded", "status"])
        record(
            "showcase.payment_refunded",
            request=request,
            obj=payment,
            details={"amount": str(refunded), "currency": payment.currency},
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
        record("showcase.payment_captured", request=request, obj=payment)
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
