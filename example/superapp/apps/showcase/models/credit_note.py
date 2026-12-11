"""A credit note: part or all of a finalised invoice taken back, line by line, with the reason."""

from __future__ import annotations

from decimal import Decimal
from typing import ClassVar

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .money import ZERO, amount_field
from .public_id import PublicIdModel


class CreditReason(models.TextChoices):
    DUPLICATE = "duplicate", _("Duplicate charge")
    UNSATISFACTORY = "product_unsatisfactory", _("Product unsatisfactory")
    ORDER_CHANGE = "order_change", _("Order change")
    FRAUDULENT = "fraudulent", _("Fraudulent charge")
    OTHER = "other", _("Other")


class CreditNote(PublicIdModel):
    public_id_prefix: ClassVar[str] = "cn"

    invoice = models.ForeignKey(
        "showcase.Invoice", verbose_name=_("invoice"), on_delete=models.PROTECT, related_name="credit_notes"
    )
    number = models.CharField(_("number"), max_length=40, unique=True)
    reason = models.CharField(_("reason"), max_length=24, choices=CreditReason.choices)
    total = amount_field(_("total"), default=ZERO)
    memo = models.TextField(_("memo"), blank=True)
    internal_note = models.TextField(_("internal note"), blank=True)
    created = models.DateTimeField(_("issued"), default=timezone.now)

    class Meta:
        verbose_name = _("credit note")
        verbose_name_plural = _("credit notes")
        ordering = ["-created"]

    def __str__(self) -> str:
        return self.number


class CreditNoteLine(models.Model):
    credit_note = models.ForeignKey(
        CreditNote, verbose_name=_("credit note"), on_delete=models.CASCADE, related_name="lines"
    )
    invoice_line = models.ForeignKey(
        "showcase.InvoiceLine", verbose_name=_("invoice line"), on_delete=models.SET_NULL, null=True, blank=True
    )
    description = models.CharField(_("description"), max_length=200)
    quantity = models.PositiveIntegerField(_("quantity"), default=1, validators=[MinValueValidator(1)])
    amount = amount_field(_("amount"))

    class Meta:
        verbose_name = _("credit note line")
        verbose_name_plural = _("credit note lines")
        ordering = ["pk"]

    def __str__(self) -> str:
        return self.description

    @property
    def total(self) -> Decimal:
        return self.amount
