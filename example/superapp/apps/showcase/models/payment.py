"""A payment: money a customer paid, or tried to pay."""

from __future__ import annotations

from decimal import Decimal
from typing import ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .money import ZERO, amount_field, currency_field
from .public_id import PublicIdModel

last4_validator = RegexValidator(r"^[0-9]{4}$", _("Enter the card's last 4 digits."))


class PaymentStatus(models.TextChoices):
    SUCCEEDED = "succeeded", _("Succeeded")
    PENDING = "pending", _("Pending")
    FAILED = "failed", _("Failed")
    REFUNDED = "refunded", _("Refunded")
    DISPUTED = "disputed", _("Disputed")
    UNCAPTURED = "uncaptured", _("Uncaptured")
    CANCELED = "canceled", _("Canceled")


class PaymentMethod(models.TextChoices):
    CARD = "card", _("Card")
    SEPA = "sepa", _("SEPA Direct Debit")
    BANK_TRANSFER = "bank_transfer", _("Bank transfer")
    PAYPAL = "paypal", _("PayPal")


class CardBrand(models.TextChoices):
    VISA = "visa", "Visa"
    MASTERCARD = "mastercard", "Mastercard"
    AMEX = "amex", "American Express"


class FailureReason(models.TextChoices):
    CARD_DECLINED = "card_declined", _("The card was declined.")
    INSUFFICIENT_FUNDS = "insufficient_funds", _("The card has insufficient funds.")
    EXPIRED_CARD = "expired_card", _("The card has expired.")
    INCORRECT_CVC = "incorrect_cvc", _("The card's security code is incorrect.")
    PROCESSING_ERROR = "processing_error", _("The payment couldn't be processed. Try again.")


# Money moved: gross volume counts these payments (a refund or dispute came after the charge).
CAPTURED = (PaymentStatus.SUCCEEDED, PaymentStatus.REFUNDED, PaymentStatus.DISPUTED)
# What reaches the balance of one captured payment.
NET = F("amount") - F("fee") - F("amount_refunded")


class PaymentQuerySet(models.QuerySet["Payment"]):
    def in_currency(self, currency: str) -> PaymentQuerySet:
        return self.filter(currency=currency)

    def between(self, start: object, end: object) -> PaymentQuerySet:
        """Created at or after ``start`` and before ``end``."""
        return self.filter(created__gte=start, created__lt=end)

    def captured(self) -> PaymentQuerySet:
        return self.filter(status__in=CAPTURED)

    def needs_attention(self) -> PaymentQuerySet:
        return self.filter(status__in=(PaymentStatus.DISPUTED, PaymentStatus.UNCAPTURED))


def captured_q() -> Q:
    return Q(status__in=CAPTURED)


class Payment(PublicIdModel):
    public_id_prefix: ClassVar[str] = "pi"

    customer = models.ForeignKey(
        "showcase.Customer", verbose_name=_("customer"), on_delete=models.PROTECT, related_name="payments"
    )
    amount = amount_field(_("amount"))
    currency = currency_field()
    fee = amount_field(_("fee"), default=ZERO)
    amount_refunded = amount_field(_("refunded"), default=ZERO)
    status = models.CharField(_("status"), max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    method = models.CharField(_("payment method"), max_length=16, choices=PaymentMethod.choices)
    card_brand = models.CharField(_("card brand"), max_length=12, choices=CardBrand.choices, blank=True)
    last4 = models.CharField(_("last 4 digits"), max_length=4, blank=True, validators=[last4_validator])
    description = models.CharField(_("description"), max_length=200, blank=True)
    failure_reason = models.CharField(_("failure reason"), max_length=20, choices=FailureReason.choices, blank=True)
    payout = models.ForeignKey(
        "showcase.Payout",
        verbose_name=_("payout"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
        help_text=_("The payout that sent this payment to your bank account."),
    )
    created = models.DateTimeField(_("created"), default=timezone.now)

    objects = PaymentQuerySet.as_manager()

    class Meta:
        verbose_name = _("payment")
        verbose_name_plural = _("payments")
        ordering = ["-created"]
        indexes = [
            models.Index(fields=["-created"], name="showcase_payment_created"),
            models.Index(fields=["status", "-created"], name="showcase_payment_status"),
            models.Index(fields=["method", "-created"], name="showcase_payment_method"),
            models.Index(fields=["currency", "created"], name="showcase_payment_currency"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount_refunded__lte=F("amount")), name="showcase_payment_refund_within_amount"
            ),
        ]

    def __str__(self) -> str:
        from ..services.money import format_money

        return f"{format_money(self.amount, self.currency)} · {self.public_id}"

    def clean(self) -> None:
        errors = {}
        if self.method != PaymentMethod.CARD and (self.card_brand or self.last4):
            errors["card_brand"] = _("Only card payments have a card brand and last 4 digits.")
        if self.status == PaymentStatus.FAILED and not self.failure_reason:
            errors["failure_reason"] = _("Say why the payment failed.")
        if self.amount is not None and self.amount_refunded is not None and self.amount_refunded > self.amount:
            errors["amount_refunded"] = _("The refund can't be more than the payment.")
        if errors:
            raise ValidationError(errors)

    @property
    def net(self) -> Decimal:
        """What reaches the balance: the amount less the fee and any refund."""
        return self.amount - self.fee - self.amount_refunded

    @property
    def can_refund(self) -> bool:
        return self.status in (PaymentStatus.SUCCEEDED, PaymentStatus.DISPUTED) and self.amount_refunded < self.amount

    @property
    def can_capture(self) -> bool:
        return self.status == PaymentStatus.UNCAPTURED
