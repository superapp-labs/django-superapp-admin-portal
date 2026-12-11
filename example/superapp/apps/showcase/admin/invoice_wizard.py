"""The invoice's status wizard (ui/wizard.py): mark it paid (an outside payment or the customer's credit), void or
uncollectible, as Stripe's "Change invoice status" drawer does.

    1  Mark invoice as            Paid or partially paid · Void · Uncollectible
    2  (paid, with credit)        Add an external payment · Apply the customer's credit balance
    3  the payment / the credit   with the summary column ("Status: Open to Paid", "Unpaid balance €0.00")
    2  (void, uncollectible)      internal notes, the summary; void warns that it is permanent
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from superapp.apps.admin_portal.ui.wizard import Step, Wizard, answered

from ..forms.invoice import (
    CreditBalanceForm,
    ExternalPaymentForm,
    MarkStatusForm,
    PaidHowForm,
    StatusNoteForm,
)
from ..models import InvoiceStatus
from ..models.money import ZERO
from ..services import invoices
from ..services.money import format_money
from ..statuses import tone_of

STATUS_WORDS = {
    "paid": InvoiceStatus.PAID.label,
    "void": InvoiceStatus.VOID.label,
    "uncollectible": InvoiceStatus.UNCOLLECTIBLE.label,
}


class InvoiceStatusWizard(Wizard):
    eyebrow = gettext_lazy("Change invoice status")

    @property
    def credit(self) -> Decimal:
        return invoices.credit_balance(self.obj.customer)

    def disabled_reason(self) -> str | None:
        if self.obj.status not in invoices.PAYABLE:
            return _("Only open and uncollectible invoices can change status.")
        return None

    def steps(self, answers: dict[str, dict[str, Any]]) -> list[Step]:
        path = [Step("mark", _("Mark invoice as"), MarkStatusForm)]
        status = answered(answers, "mark", "status")
        if status == "paid":
            if self.credit > ZERO:
                path.append(Step("how", _("Mark invoice as paid or partially paid"), PaidHowForm))
            if answered(answers, "how", "method") == "balance":
                path.append(Step("balance", _("Apply the customer's credit balance"), CreditBalanceForm, summary=True))
            else:
                path.append(Step("payment", _("Add an external payment"), ExternalPaymentForm, summary=True))
        elif status == "void":
            path.append(Step("void", _("Mark invoice as void"), StatusNoteForm, summary=True,
                             notice=_("Voiding is permanent. The invoice stays in your records but can't be paid.")))  # fmt: skip
        elif status == "uncollectible":
            path.append(Step("uncollectible", _("Mark invoice as uncollectible"), StatusNoteForm, summary=True))
        else:
            # Not chosen yet: the longest path, so the header can say "Step 1 of 3".
            path.append(Step("payment", _("Add an external payment"), ExternalPaymentForm, summary=True))
            if self.credit > ZERO:
                path.insert(1, Step("how", _("Mark invoice as paid or partially paid"), PaidHowForm))
        return path

    def get_form_kwargs(self, step: Step, answers: dict[str, dict[str, Any]]) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"invoice": self.obj}
        if step.name in ("how", "balance"):
            kwargs["credit"] = self.credit
        return kwargs

    def summary(self, answers: dict[str, dict[str, Any]]) -> dict[str, Any]:
        invoice = self.obj
        status = answered(answers, "mark", "status", "paid")
        due = invoice.amount_due
        events = []
        to = status
        if status == "paid":
            if answered(answers, "how", "method") == "balance":
                amount = answered(answers, "balance", "amount") or min(self.credit, due)
            else:
                amount = answered(answers, "payment", "amount") or due
            due = max(due - amount, ZERO)
            events.append(_("%(amount)s payment applied") % {"amount": format_money(amount, invoice.currency)})
            to = "paid" if due == ZERO else invoice.status
        return {
            "title": str(invoice),
            "events": events,
            "from": (tone_of("invoice", invoice.status), invoice.get_status_display()),
            "to": (tone_of("invoice", to), STATUS_WORDS.get(to) or invoice.get_status_display()),
            "rows": [(_("Unpaid balance"), format_money(due, invoice.currency))],
        }

    def done(self, answers: dict[str, dict[str, Any]]) -> None:
        status = answered(answers, "mark", "status")
        request = self.request
        if status == "void":
            invoices.void(self.obj.pk, note=answered(answers, "void", "note", ""), request=request)
        elif status == "uncollectible":
            invoices.mark_uncollectible(self.obj.pk, note=answered(answers, "uncollectible", "note", ""), request=request)
        elif "balance" in answers:
            payment = invoices.Payment(amount=answers["balance"]["amount"], note=answers["balance"]["note"], from_balance=True)
            invoices.pay(self.obj.pk, payment, request=request)
        else:
            data = answers["payment"]
            payment = invoices.Payment(
                amount=data["amount"], paid_on=data["paid_on"], method=data["method"], reference=data["reference"],
                note=data["note"],
            )  # fmt: skip
            invoices.pay(self.obj.pk, payment, request=request)
