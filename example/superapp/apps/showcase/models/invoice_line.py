"""One line of an invoice: a description, a quantity and a unit price."""

from __future__ import annotations

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from .money import ZERO, amount_field


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(
        "showcase.Invoice", verbose_name=_("invoice"), on_delete=models.CASCADE, related_name="lines"
    )
    description = models.CharField(_("description"), max_length=200)
    quantity = models.PositiveIntegerField(_("quantity"), default=1, validators=[MinValueValidator(1)])
    unit_amount = amount_field(_("unit price"))

    class Meta:
        verbose_name = _("invoice line")
        verbose_name_plural = _("invoice lines")
        ordering = ["pk"]

    def __str__(self) -> str:
        return self.description

    @property
    def amount(self) -> Decimal:
        if self.unit_amount is None or self.quantity is None:
            return ZERO
        return self.unit_amount * self.quantity
