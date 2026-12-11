"""An invoice: what a customer owes, line by line (InvoiceLine).

A draft has no number yet: it gets the next one when it is finalised (services/invoices.py `finalize`), so drafts
that are thrown away leave no gaps. What is still owed is the total less what was credited (credit notes) and paid.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, ClassVar

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .money import ZERO, amount_field, currency_field
from .public_id import PublicIdModel


class InvoiceStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    OPEN = "open", _("Open")
    PAID = "paid", _("Paid")
    VOID = "void", _("Void")
    UNCOLLECTIBLE = "uncollectible", _("Uncollectible")


class PaymentTerms(models.IntegerChoices):
    NOW = 0, _("Due on receipt")
    WEEK = 7, _("Due in 7 days")
    TWO_WEEKS = 14, _("Due in 14 days")
    MONTH = 30, _("Due in 30 days")
    TWO_MONTHS = 60, _("Due in 60 days")


class InvoiceQuerySet(models.QuerySet["Invoice"]):
    def overdue(self) -> InvoiceQuerySet:
        return self.filter(status=InvoiceStatus.OPEN, due_date__lt=timezone.localdate())


class Invoice(PublicIdModel):
    public_id_prefix: ClassVar[str] = "in"

    number = models.CharField(_("number"), max_length=32, unique=True, null=True, blank=True)
    customer = models.ForeignKey(
        "showcase.Customer", verbose_name=_("customer"), on_delete=models.PROTECT, related_name="invoices"
    )
    status = models.CharField(_("status"), max_length=14, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)
    total = amount_field(_("total"), default=ZERO, editable=False)
    amount_paid = amount_field(_("amount paid"), default=ZERO, editable=False)
    amount_credited = amount_field(_("amount credited"), default=ZERO, editable=False)
    currency = currency_field(help_text=_("Changing the currency keeps the items and their amounts."))
    days_until_due = models.PositiveSmallIntegerField(
        _("payment due"), choices=PaymentTerms.choices, default=PaymentTerms.MONTH
    )
    due_date = models.DateField(_("due date"), null=True, blank=True)
    memo = models.TextField(_("memo"), blank=True, help_text=_("Shown under the items, e.g. “Thanks for your business!”"))
    footer = models.TextField(_("footer"), blank=True, help_text=_("Shown at the bottom of every page."))
    created = models.DateTimeField(_("created"), default=timezone.now)
    finalized_at = models.DateTimeField(_("finalised"), null=True, blank=True, editable=False)

    objects = InvoiceQuerySet.as_manager()

    class Meta:
        verbose_name = _("invoice")
        verbose_name_plural = _("invoices")
        ordering = ["-created"]
        indexes = [
            models.Index(fields=["-created"], name="showcase_invoice_created"),
            models.Index(fields=["status", "-created"], name="showcase_invoice_status"),
            models.Index(fields=["due_date"], name="showcase_invoice_due"),
        ]

    def __str__(self) -> str:
        return self.number or self.public_id

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.number and self.status != InvoiceStatus.DRAFT:
            from ..services.invoices import next_number

            self.number = next_number()
        super().save(*args, **kwargs)

    @property
    def is_overdue(self) -> bool:
        return self.status == InvoiceStatus.OPEN and self.due_date is not None and self.due_date < timezone.localdate()

    @property
    def is_draft(self) -> bool:
        return self.status == InvoiceStatus.DRAFT

    @property
    def amount_due(self) -> Decimal:
        """What the customer still owes: the total less credit notes and payments (never below zero)."""
        return max(self.total - self.amount_credited - self.amount_paid, ZERO)

    @property
    def creditable(self) -> Decimal:
        """What credit notes can still take off: the total less what earlier ones credited."""
        return max(self.total - self.amount_credited, ZERO)
