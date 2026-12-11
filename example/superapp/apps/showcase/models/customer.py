"""A customer: someone who pays the business."""

from __future__ import annotations

from typing import Any, ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .money import ZERO, Country, amount_field, currency_field
from .public_id import PublicIdModel

MAX_TAGS = 10
MAX_TAG_LENGTH = 24
phone_validator = RegexValidator(r"^\+?[0-9 ()-]{6,24}$", _("Enter a phone number, e.g. +49 30 1234567."))


def validate_tags(value: Any) -> None:
    """A short list of short words."""
    if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
        raise ValidationError(_("Tags are a list of words."))
    if len(value) > MAX_TAGS:
        raise ValidationError(_("Use at most %(n)d tags.") % {"n": MAX_TAGS})
    if any(not tag.strip() or len(tag) > MAX_TAG_LENGTH for tag in value):
        raise ValidationError(_("Each tag has 1 to %(n)d characters.") % {"n": MAX_TAG_LENGTH})


def validate_metadata(value: Any) -> None:
    if not isinstance(value, dict):
        raise ValidationError(_("Metadata is a set of keys and values."))


class CustomerQuerySet(models.QuerySet["Customer"]):
    def with_spend(self) -> CustomerQuerySet:
        """Each customer's total spend and number of successful payments, in the same query."""
        from .payment import PaymentStatus

        succeeded = Q(payments__status=PaymentStatus.SUCCEEDED)
        return self.annotate(
            total_spend=Coalesce(
                Sum("payments__amount", filter=succeeded),
                Value(ZERO),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            ),
            payment_count=Count("payments", filter=succeeded),
        )


class Customer(PublicIdModel):
    public_id_prefix: ClassVar[str] = "cus"

    name = models.CharField(_("name"), max_length=120)
    email = models.EmailField(_("email"))
    country = models.CharField(_("country"), max_length=2, choices=Country.choices, default=Country.DE)
    phone = models.CharField(_("phone"), max_length=24, blank=True, validators=[phone_validator])
    balance = amount_field(_("balance"), signed=True, default=ZERO, help_text=_("Negative: credit the customer has."))
    currency = currency_field()
    tags = models.JSONField(_("tags"), default=list, blank=True, validators=[validate_tags])
    metadata = models.JSONField(_("metadata"), default=dict, blank=True, validators=[validate_metadata])
    created = models.DateTimeField(_("created"), default=timezone.now)

    objects = CustomerQuerySet.as_manager()

    class Meta:
        verbose_name = _("customer")
        verbose_name_plural = _("customers")
        ordering = ["-created"]
        indexes = [
            models.Index(fields=["-created"], name="showcase_customer_created"),
            models.Index(fields=["email"], name="showcase_customer_email"),
            models.Index(fields=["country", "-created"], name="showcase_customer_country"),
        ]

    def __str__(self) -> str:
        return self.name or self.email
