"""Money and places shared by the showcase's models: currencies, countries and the amount field."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

MAX_DIGITS = 12
DECIMAL_PLACES = 2
ZERO = Decimal("0.00")


class Currency(models.TextChoices):
    EUR = "EUR", _("Euro")
    USD = "USD", _("US dollar")
    GBP = "GBP", _("Pound sterling")


CURRENCY_SYMBOLS = {Currency.EUR: "€", Currency.USD: "$", Currency.GBP: "£"}


class Country(models.TextChoices):
    AT = "AT", _("Austria")
    AU = "AU", _("Australia")
    BE = "BE", _("Belgium")
    CA = "CA", _("Canada")
    DE = "DE", _("Germany")
    ES = "ES", _("Spain")
    FR = "FR", _("France")
    GB = "GB", _("United Kingdom")
    IE = "IE", _("Ireland")
    IT = "IT", _("Italy")
    NL = "NL", _("Netherlands")
    PL = "PL", _("Poland")
    RO = "RO", _("Romania")
    SE = "SE", _("Sweden")
    US = "US", _("United States")


def amount_field(verbose_name: Any, *, signed: bool = False, **kwargs: Any) -> models.DecimalField:
    """An amount in a currency's main unit (24.00), never negative unless ``signed`` (a balance)."""
    validators = [] if signed else [MinValueValidator(ZERO)]
    return models.DecimalField(
        verbose_name, max_digits=MAX_DIGITS, decimal_places=DECIMAL_PLACES, validators=validators, **kwargs
    )


def currency_field(**kwargs: Any) -> models.CharField:
    return models.CharField(_("currency"), max_length=3, choices=Currency.choices, default=Currency.EUR, **kwargs)
