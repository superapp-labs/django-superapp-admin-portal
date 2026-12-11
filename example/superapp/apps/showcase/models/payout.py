"""A payout: money sent from the balance to the business's bank account."""

from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .money import amount_field, currency_field
from .public_id import PublicIdModel


class PayoutStatus(models.TextChoices):
    PAID = "paid", _("Paid")
    PENDING = "pending", _("Pending")
    IN_TRANSIT = "in_transit", _("In transit")
    FAILED = "failed", _("Failed")


UPCOMING = (PayoutStatus.PENDING, PayoutStatus.IN_TRANSIT)


class PayoutQuerySet(models.QuerySet["Payout"]):
    def upcoming(self) -> PayoutQuerySet:
        return self.filter(status__in=UPCOMING)


class Payout(PublicIdModel):
    public_id_prefix: ClassVar[str] = "po"

    amount = amount_field(_("amount"))
    currency = currency_field()
    status = models.CharField(_("status"), max_length=10, choices=PayoutStatus.choices, default=PayoutStatus.PENDING)
    arrival_date = models.DateField(_("arrives"))
    destination = models.CharField(_("bank account"), max_length=40, default="DE89 •••• 3000")
    created = models.DateTimeField(_("created"), default=timezone.now)

    objects = PayoutQuerySet.as_manager()

    class Meta:
        verbose_name = _("payout")
        verbose_name_plural = _("payouts")
        ordering = ["-arrival_date", "-created"]
        indexes = [models.Index(fields=["status", "-arrival_date"], name="showcase_payout_status")]

    def __str__(self) -> str:
        from ..services.money import format_money

        return f"{format_money(self.amount, self.currency)} · {self.public_id}"
