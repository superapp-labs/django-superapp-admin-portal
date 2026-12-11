"""A product the business sells; its prices are Price rows."""

from __future__ import annotations

from typing import ClassVar

from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .public_id import PublicIdModel

DEFAULT_LABEL_COLOR = "#2563EB"
hex_color_validator = RegexValidator(r"^#[0-9A-Fa-f]{6}$", _("Enter a colour as #RRGGBB."))


class ProductQuerySet(models.QuerySet["Product"]):
    def active(self) -> ProductQuerySet:
        return self.filter(active=True)


class Product(PublicIdModel):
    public_id_prefix: ClassVar[str] = "prod"

    name = models.CharField(_("name"), max_length=120)
    description = models.TextField(_("description"), blank=True)
    active = models.BooleanField(_("active"), default=True, help_text=_("Only active products can be sold."))
    unit_label = models.CharField(_("unit label"), max_length=12, blank=True, help_text=_("e.g. seat, GB, user"))
    label_color = models.CharField(
        _("label colour"), max_length=7, default=DEFAULT_LABEL_COLOR, validators=[hex_color_validator]
    )
    created = models.DateTimeField(_("created"), default=timezone.now)

    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = _("product")
        verbose_name_plural = _("products")
        ordering = ["name"]
        indexes = [models.Index(fields=["active", "name"], name="showcase_product_active")]

    def __str__(self) -> str:
        return self.name
