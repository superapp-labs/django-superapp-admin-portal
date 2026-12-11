"""Invoices: numbers, totals, finalising and sending, status changes, duplicates and credit notes.

Every change locks the invoice row first (select_for_update), checks the status it may start from, and records what
happened in the audit trail: the record page's timeline shows those entries.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.audit import record

from ..models import Customer, Invoice, InvoiceLine, InvoiceStatus
from ..models.credit_note import CreditNote, CreditNoteLine
from ..models.money import ZERO
from .money import format_money

NUMBER_PREFIX = "ACME"
PAYMENT_TERMS_DAYS = 30
# Statuses a payment, a void or "uncollectible" may start from.
PAYABLE = (InvoiceStatus.OPEN, InvoiceStatus.UNCOLLECTIBLE)
CREDITABLE = (InvoiceStatus.OPEN, InvoiceStatus.PAID)


def summary(*parts: Any) -> str:
    """The line under an event in the record's timeline: its non-empty parts ("€302.00 · Cash · Ref. 0042")."""
    return " · ".join(str(part) for part in parts if part)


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


def lines_total(invoice: Invoice) -> Decimal:
    total: Decimal = InvoiceLine.objects.filter(invoice=invoice).aggregate(
        total=Coalesce(
            Sum(F("quantity") * F("unit_amount")),
            Value(ZERO),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )["total"]
    return total


def recalculate_total(invoice: Invoice) -> None:
    """The invoice's total from its lines, in one query and one update."""
    total = lines_total(invoice)
    with transaction.atomic():
        Invoice.objects.filter(pk=invoice.pk).update(total=total)
    invoice.total = total


def due_date_if_finalised(invoice: Invoice, today: date | None = None) -> date:
    """The due date the invoice gets when it is finalised today (its payment terms from today)."""
    return (today or timezone.localdate()) + timedelta(days=invoice.days_until_due)


def _locked(invoice_id: int) -> Invoice:
    return Invoice.objects.select_for_update().select_related("customer").get(pk=invoice_id)


def finalize(invoice_id: int, *, send: bool = False, request: Any = None) -> Invoice:
    """A draft becomes open: it gets its number and due date, and (``send``) goes to the customer by email."""
    with transaction.atomic():
        invoice = _locked(invoice_id)
        if invoice.status != InvoiceStatus.DRAFT:
            raise ValidationError(_("Only a draft can be finalised."))
        if not invoice.lines.exists():
            raise ValidationError(_("Add an item to the invoice before you finalise it."))
        invoice.total = lines_total(invoice)
        invoice.status = InvoiceStatus.OPEN
        invoice.number = invoice.number or next_number()
        invoice.due_date = due_date_if_finalised(invoice)
        invoice.finalized_at = timezone.now()
        invoice.save(update_fields=["total", "status", "number", "due_date", "finalized_at"])
        due = _("%(amount)s due %(date)s") % {"amount": format_money(invoice.total, invoice.currency),
                                               "date": date_format(invoice.due_date, "j M Y")}  # fmt: skip
        record("showcase.invoice_finalized", request=request, obj=invoice,
               details={"number": invoice.number, "summary": summary(invoice.number, due)})  # fmt: skip
        if send:
            _record_sent(invoice, request)
    return invoice


def send(invoice_id: int, *, request: Any = None) -> Invoice:
    """Send an invoice to the customer (finalising a draft first; the email itself is the mail backend's)."""
    with transaction.atomic():
        invoice = _locked(invoice_id)
        if invoice.status == InvoiceStatus.DRAFT:
            return finalize(invoice_id, send=True, request=request)
        if invoice.status != InvoiceStatus.OPEN:
            raise ValidationError(_("Only draft and open invoices can be sent."))
        if invoice.due_date is None:
            invoice.due_date = timezone.localdate() + timedelta(days=PAYMENT_TERMS_DAYS)
            invoice.save(update_fields=["due_date"])
        _record_sent(invoice, request)
    return invoice


def _record_sent(invoice: Invoice, request: Any) -> None:
    to = invoice.customer.email
    record("showcase.invoice_sent", request=request, obj=invoice,
           details={"to": to, "summary": _("Emailed to %(email)s") % {"email": to}})  # fmt: skip


@dataclass(frozen=True)
class Payment:
    """A payment recorded against an invoice: from outside the platform (cash, a cheque) or the customer's credit."""

    amount: Decimal
    paid_on: date | None = None
    method: str = ""
    reference: str = ""
    note: str = ""
    from_balance: bool = False


def pay(invoice_id: int, payment: Payment, *, request: Any = None) -> Invoice:
    """Record a payment: what is owed goes down by its amount; nothing owed any more makes the invoice paid. From the
    customer's credit balance, the balance goes down by as much."""
    with transaction.atomic():
        invoice = _locked(invoice_id)
        if invoice.status not in PAYABLE:
            raise ValidationError(_("Only open and uncollectible invoices can be paid."))
        if payment.amount <= ZERO or payment.amount > invoice.amount_due:
            raise ValidationError(
                _("Enter an amount up to %(due)s.") % {"due": format_money(invoice.amount_due, invoice.currency)}
            )
        if payment.from_balance:
            customer = Customer.objects.select_for_update().get(pk=invoice.customer_id)
            if payment.amount > credit_balance(customer):
                raise ValidationError(_("The customer's credit balance is smaller than that."))
            customer.balance += payment.amount
            customer.save(update_fields=["balance"])
        invoice.amount_paid += payment.amount
        fields = ["amount_paid"]
        if invoice.amount_due == ZERO:
            invoice.status = InvoiceStatus.PAID
            fields.append("status")
        invoice.save(update_fields=fields)
        details = {
            "amount": format_money(payment.amount, invoice.currency),
            "method": _("Credit balance") if payment.from_balance else payment.method,
            "reference": payment.reference,
            "paid_on": payment.paid_on.isoformat() if payment.paid_on else "",
            "note": payment.note,
        }
        reference = _("Ref. %(reference)s") % {"reference": payment.reference} if payment.reference else ""
        details["summary"] = summary(details["amount"], details["method"], reference, payment.note)
        record("showcase.invoice_payment_applied", request=request, obj=invoice, details=details)
        if invoice.status == InvoiceStatus.PAID:
            record("showcase.invoice_paid", request=request, obj=invoice)
    return invoice


def credit_balance(customer: Customer) -> Decimal:
    """The credit a customer has with the business (a negative balance), else zero."""
    return max(-customer.balance, ZERO)


def void(invoice_id: int, *, note: str = "", request: Any = None) -> Invoice:
    """Void an open or uncollectible invoice: nothing is owed any more, and it can't be paid."""
    with transaction.atomic():
        invoice = _locked(invoice_id)
        if invoice.status not in PAYABLE:
            raise ValidationError(_("Only open and uncollectible invoices can be voided."))
        invoice.status = InvoiceStatus.VOID
        invoice.save(update_fields=["status"])
        record("showcase.invoice_voided", request=request, obj=invoice, details={"note": note, "summary": note})
    return invoice


def mark_uncollectible(invoice_id: int, *, note: str = "", request: Any = None) -> Invoice:
    """No payment is expected any more; one can still be recorded if the customer pays after all."""
    with transaction.atomic():
        invoice = _locked(invoice_id)
        if invoice.status != InvoiceStatus.OPEN:
            raise ValidationError(_("Only open invoices can be marked uncollectible."))
        invoice.status = InvoiceStatus.UNCOLLECTIBLE
        invoice.save(update_fields=["status"])
        record("showcase.invoice_uncollectible", request=request, obj=invoice,
               details={"note": note, "summary": note})  # fmt: skip
    return invoice


def duplicate(invoice: Invoice, *, request: Any = None) -> Invoice:
    """A new draft with the invoice's customer, currency, terms, memo, footer and items (never its payments or credit
    notes)."""
    with transaction.atomic():
        copy = Invoice.objects.create(
            customer_id=invoice.customer_id, currency=invoice.currency, days_until_due=invoice.days_until_due,
            memo=invoice.memo, footer=invoice.footer,
        )  # fmt: skip
        InvoiceLine.objects.bulk_create(
            InvoiceLine(invoice=copy, description=line.description, quantity=line.quantity, unit_amount=line.unit_amount)
            for line in invoice.lines.all()
        )
        recalculate_total(copy)
        source = invoice.number or _("a draft")
        record("showcase.invoice_duplicated", request=request, obj=copy,
               details={"from": str(invoice), "summary": _("Copied from %(source)s") % {"source": source}})  # fmt: skip
    return copy


@dataclass(frozen=True)
class CreditLine:
    """One line of a credit note: the invoice line it credits, how many and how much."""

    invoice_line: InvoiceLine
    quantity: int
    amount: Decimal


def issue_credit_note(  # noqa: PLR0913 - keyword-only parts of one credit note
    invoice_id: int, *, reason: str, lines: list[CreditLine], memo: str = "", note: str = "", request: Any = None
) -> CreditNote:
    """Credit part or all of a finalised invoice: what is owed goes down by the credit note's total (to zero: paid)."""
    with transaction.atomic():
        invoice = _locked(invoice_id)
        if invoice.status not in CREDITABLE:
            raise ValidationError(_("Only open and paid invoices can be credited."))
        if not lines:
            raise ValidationError(_("Choose at least one item to credit."))
        total = sum((line.amount for line in lines), ZERO)
        if total <= ZERO:
            raise ValidationError(_("The credit note's total must be more than zero."))
        if total > invoice.creditable:
            raise ValidationError(
                _("You can credit at most %(left)s on this invoice.")
                % {"left": format_money(invoice.creditable, invoice.currency)}
            )
        sequence = invoice.credit_notes.count() + 1
        note_row = CreditNote.objects.create(
            invoice=invoice, number=f"{invoice.number}-CN-{sequence:02d}", reason=reason, total=total, memo=memo,
            internal_note=note,
        )  # fmt: skip
        CreditNoteLine.objects.bulk_create(
            CreditNoteLine(credit_note=note_row, invoice_line=line.invoice_line, description=line.invoice_line.description,
                           quantity=line.quantity, amount=line.amount)
            for line in lines
        )  # fmt: skip
        invoice.amount_credited += total
        fields = ["amount_credited"]
        if invoice.status == InvoiceStatus.OPEN and invoice.amount_due == ZERO:
            invoice.status = InvoiceStatus.PAID
            fields.append("status")
        invoice.save(update_fields=fields)
        record(
            "showcase.credit_note_issued", request=request, obj=invoice,
            details={"number": note_row.number, "reason": note_row.get_reason_display(),
                     "amount": format_money(total, invoice.currency),
                     "summary": summary(note_row.number, format_money(total, invoice.currency),
                                        note_row.get_reason_display())},
        )  # fmt: skip
    return note_row
