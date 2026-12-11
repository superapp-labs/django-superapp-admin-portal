"""Invoices: numbers, totals, sending and voiding."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.audit import record

from ..models import Invoice, InvoiceLine, InvoiceStatus
from ..models.money import ZERO

NUMBER_PREFIX = "ACME"
PAYMENT_TERMS_DAYS = 30


def next_number() -> str:
    """The next invoice number ("ACME-0042"), one more than the highest used."""
    last = (
        Invoice.objects.filter(number__startswith=f"{NUMBER_PREFIX}-")
        .order_by("-number")
        .values_list("number", flat=True)
        .first()
    )
    sequence = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{NUMBER_PREFIX}-{sequence:04d}"


def recalculate_total(invoice: Invoice) -> None:
    """The invoice's total from its lines, in one query and one update."""
    total = InvoiceLine.objects.filter(invoice=invoice).aggregate(
        total=Coalesce(
            Sum(F("quantity") * F("unit_amount")),
            Value(ZERO),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )["total"]
    with transaction.atomic():
        Invoice.objects.filter(pk=invoice.pk).update(total=total)
    invoice.total = total


def send(invoice_id: int, *, request: Any = None) -> Invoice:
    """Finalise a draft and send it to the customer: it becomes open (the email itself is the mail backend's)."""
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().select_related("customer").get(pk=invoice_id)
        if invoice.status not in (InvoiceStatus.DRAFT, InvoiceStatus.OPEN):
            raise ValidationError(_("Only draft and open invoices can be sent."))
        if not invoice.lines.exists():
            raise ValidationError(_("Add a line to the invoice before you send it."))
        invoice.status = InvoiceStatus.OPEN
        if invoice.due_date is None:
            invoice.due_date = timezone.localdate() + timedelta(days=PAYMENT_TERMS_DAYS)
        invoice.save(update_fields=["status", "due_date"])
        record("showcase.invoice_sent", request=request, obj=invoice, details={"to": invoice.customer.email})
    return invoice


def void(invoice_id: int, *, request: Any = None) -> Invoice:
    """Void an open invoice: nothing is owed any more."""
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status != InvoiceStatus.OPEN:
            raise ValidationError(_("Only open invoices can be voided."))
        invoice.status = InvoiceStatus.VOID
        invoice.save(update_fields=["status"])
        record("showcase.invoice_voided", request=request, obj=invoice)
    return invoice
