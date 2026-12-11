"""The showcase's settings group on the Settings page: payments (README.md "Settings groups")."""

from __future__ import annotations

from typing import ClassVar

from django.core.validators import MinLengthValidator, RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.settings_groups.models import SettingsGroup

from .money import Currency

DEFAULT_DESCRIPTOR = "ACME INC"
descriptor_validator = RegexValidator(r"^[A-Za-z0-9 .\-]+$", _("Use letters, digits, spaces, dots and hyphens only."))


class PaymentSettings(SettingsGroup):
    settings_label: ClassVar = _("Payments")
    settings_description: ClassVar = _("Default currency, what customers see on their statements, and receipts")
    settings_section: ClassVar = _("Product settings")
    settings_icon: ClassVar[str] = "receipt"
    secret_fields: ClassVar[tuple[str, ...]] = ("webhook_signing_secret",)
    audit_values: ClassVar[tuple[str, ...]] = ("default_currency", "statement_descriptor", "send_receipts")

    default_currency = models.CharField(
        _("default currency"),
        max_length=3,
        choices=Currency.choices,
        default=Currency.EUR,
        help_text=_("Reports and the overview show amounts in this currency."),
    )
    statement_descriptor = models.CharField(
        _("statement descriptor"),
        max_length=22,
        default=DEFAULT_DESCRIPTOR,
        validators=[MinLengthValidator(5), descriptor_validator],
        help_text=_("What customers see on their card statements: 5 to 22 characters."),
    )
    webhook_signing_secret = models.CharField(
        _("webhook signing secret"),
        max_length=200,
        blank=True,
        default="",
        help_text=_("Checks that webhook events come from your payment provider."),
    )
    send_receipts = models.BooleanField(
        _("email receipts"), default=True, help_text=_("Customers get a receipt after each successful payment.")
    )

    class Meta(SettingsGroup.Meta):
        verbose_name = _("payment settings")
