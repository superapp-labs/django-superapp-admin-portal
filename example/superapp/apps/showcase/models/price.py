"""A price of a product: an amount in a currency, once or every month or year."""

from __future__ import annotations

from decimal import Decimal
from typing import ClassVar

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .money import amount_field, currency_field
from .public_id import PublicIdModel

MONTHS_PER_YEAR = 12


class Interval(models.TextChoices):
    ONE_TIME = "one_time", _("One time")
    MONTH = "month", _("Monthly")
    YEAR = "year", _("Yearly")


class PriceQuerySet(models.QuerySet["Price"]):
    def active(self) -> PriceQuerySet:
        return self.filter(active=True, product__active=True)

    def recurring(self) -> PriceQuerySet:
        return self.exclude(interval=Interval.ONE_TIME)


class Price(PublicIdModel):
    public_id_prefix: ClassVar[str] = "price"

    product = models.ForeignKey(
        "showcase.Product", verbose_name=_("product"), on_delete=models.CASCADE, related_name="prices"
    )
    nickname = models.CharField(_("nickname"), max_length=60, blank=True, help_text=_("Shown only to your team."))
    amount = amount_field(_("amount"))
    currency = currency_field()
    interval = models.CharField(_("billing period"), max_length=10, choices=Interval.choices, default=Interval.MONTH)
    active = models.BooleanField(_("active"), default=True)
    created = models.DateTimeField(_("created"), default=timezone.now)

    objects = PriceQuerySet.as_manager()

    class Meta:
        verbose_name = _("price")
        verbose_name_plural = _("prices")
        ordering = ["product__name", "amount"]
        indexes = [models.Index(fields=["product", "active"], name="showcase_price_product")]

    def __str__(self) -> str:
        from ..services.money import format_money

        amount = format_money(self.amount, self.currency)
        if self.interval == Interval.ONE_TIME:
            return amount
        period = _("month") if self.interval == Interval.MONTH else _("year")
        return f"{amount} / {period}"

    @property
    def monthly_amount(self) -> Decimal:
        """What the price adds to monthly recurring revenue (0 for one-time prices)."""
        if self.interval == Interval.MONTH:
            return self.amount
        if self.interval == Interval.YEAR:
            return (self.amount / MONTHS_PER_YEAR).quantize(Decimal("0.01"))
        return Decimal("0.00")
