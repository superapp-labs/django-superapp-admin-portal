"""The invoice's forms: the editor's (the invoice and its lines), the status wizard's steps and the credit note."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django import forms
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.components.inputs import CurrencyInput, DateInput

from .. import inputs
from ..models import Invoice, InvoiceLine
from ..models.credit_note import CreditReason
from ..models.money import ZERO
from ..services import invoices
from ..services.money import format_money

CENT = Decimal("0.01")


class InvoiceEditorForm(forms.ModelForm):
    """The editor's fields: the customer first (everything else waits for it), currency, terms, memo and footer."""

    class Meta:
        model = Invoice
        fields = ("customer", "currency", "days_until_due", "memo", "footer")
        widgets = {"memo": inputs.auto_textarea(), "footer": inputs.auto_textarea()}
        help_texts = {
            "customer": _("Pick the customer to bill: the rest of the invoice opens once you have."),
            "currency": _("Changing the currency keeps the items and their amounts."),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if "memo" in self.fields:
            self.fields["memo"].widget.attrs["placeholder"] = _("Thanks for your business!")
        if "days_until_due" in self.fields:
            due = invoices.due_date_if_finalised(self.instance)
            self.fields["days_until_due"].help_text = _(
                "Counted from the day the invoice is finalised (%(date)s if finalised today with these terms)."
            ) % {"date": date_format(due, "j M Y")}


class InvoiceLineForm(forms.ModelForm):
    """A line of the editor: what was sold, how many, at what price (the price in the invoice's currency)."""

    class Meta:
        model = InvoiceLine
        fields = ("description", "quantity", "unit_amount")
        labels = {"description": _("Item"), "quantity": _("Qty"), "unit_amount": _("Price")}
        error_messages = {"description": {"required": _("Item name can't be empty.")}}

    def __init__(self, *args: Any, currency: str = "EUR", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        price = self.fields.get("unit_amount")  # only the editor edits the price
        if price is not None:
            price.widget = CurrencyInput(currency=currency, attrs={"step": "0.01", "min": "0"})
            price.error_messages["required"] = _("Enter a price (0 is fine).")
        if "quantity" in self.fields:
            self.fields["quantity"].widget.attrs.update({"min": "1", "inputmode": "numeric"})


# ------------------------------------------------------------------------------------------------- status wizard
STATUS_DESCRIPTIONS = {
    "paid": _("Record a payment made outside the platform, or apply the customer's credit."),
    "void": _("This invoice was finalised by mistake or holds an error."),
    "uncollectible": _("No payment is expected. You can still record one if the customer pays."),
}


class MarkStatusForm(forms.Form):
    status = forms.ChoiceField(label=_("New status"), widget=inputs.radio_cards())

    def __init__(self, *args: Any, invoice: Invoice, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        choices = [("paid", _("Paid or partially paid")), ("void", _("Void"))]
        if invoice.status == "open":
            choices.append(("uncollectible", _("Uncollectible")))
        self.fields["status"].choices = choices
        widget = self.fields["status"].widget
        if hasattr(widget, "descriptions"):
            widget.descriptions = dict(STATUS_DESCRIPTIONS)
        self.fields["status"].error_messages["required"] = _("Choose the invoice's new status.")


class PaidHowForm(forms.Form):
    method = forms.ChoiceField(label=_("How it was paid"), widget=inputs.radio_cards())

    def __init__(self, *args: Any, invoice: Invoice, credit: Decimal, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["method"].choices = [
            ("external", _("Add an external payment")),
            ("balance", _("Apply the customer's credit balance")),
        ]
        widget = self.fields["method"].widget
        if hasattr(widget, "descriptions"):
            widget.descriptions = {
                "external": _("A payment made outside the platform, for example cash or a cheque."),
                "balance": _("%(credit)s of credit is available.") % {"credit": format_money(credit, invoice.currency)},
            }
        self.fields["method"].error_messages["required"] = _("Choose how the invoice was paid.")


class ExternalPaymentForm(forms.Form):
    amount = forms.DecimalField(label=_("Amount paid"), max_digits=12, decimal_places=2, min_value=CENT)
    paid_on = forms.DateField(label=_("Effective date"), widget=DateInput())
    method = forms.CharField(label=_("Payment type"), max_length=60, widget=inputs.text(_("E.g. cash")))
    reference = forms.CharField(
        label=_("Reference number"), max_length=60, required=False, widget=inputs.text(_("E.g. cheque number"))
    )
    note = forms.CharField(
        label=_("Internal notes"), max_length=500, required=False, widget=inputs.auto_textarea(),
        help_text=_("Only your team sees this."),
    )  # fmt: skip

    def __init__(self, *args: Any, invoice: Invoice, **kwargs: Any) -> None:
        kwargs.setdefault("initial", {})
        kwargs["initial"] = {"amount": invoice.amount_due, "paid_on": timezone.localdate(), **kwargs["initial"]}
        super().__init__(*args, **kwargs)
        self.invoice = invoice
        self.fields["amount"].widget = CurrencyInput(currency=invoice.currency, attrs={"step": "0.01"})
        self.fields["amount"].max_value = invoice.amount_due
        self.fields["method"].error_messages["required"] = _("Enter a payment type.")

    def clean_amount(self) -> Decimal:
        amount: Decimal = self.cleaned_data["amount"]
        if amount > self.invoice.amount_due:
            raise forms.ValidationError(
                _("Enter an amount up to %(due)s.") % {"due": format_money(self.invoice.amount_due, self.invoice.currency)}
            )
        return amount

    def clean_paid_on(self) -> Any:
        paid_on = self.cleaned_data["paid_on"]
        if paid_on > timezone.localdate():
            raise forms.ValidationError(_("The payment can't be in the future."))
        return paid_on


class CreditBalanceForm(forms.Form):
    amount = forms.DecimalField(label=_("Amount to apply"), max_digits=12, decimal_places=2, min_value=CENT)
    note = forms.CharField(
        label=_("Internal notes"), max_length=500, required=False, widget=inputs.auto_textarea(),
        help_text=_("Only your team sees this."),
    )  # fmt: skip

    def __init__(self, *args: Any, invoice: Invoice, credit: Decimal, **kwargs: Any) -> None:
        most = min(credit, invoice.amount_due)
        kwargs.setdefault("initial", {})
        kwargs["initial"] = {"amount": most, **kwargs["initial"]}
        super().__init__(*args, **kwargs)
        self.most = most
        self.invoice = invoice
        self.fields["amount"].widget = CurrencyInput(currency=invoice.currency, attrs={"step": "0.01"})
        self.fields["amount"].help_text = _("Up to %(most)s.") % {"most": format_money(most, invoice.currency)}

    def clean_amount(self) -> Decimal:
        amount: Decimal = self.cleaned_data["amount"]
        if amount > self.most:
            raise forms.ValidationError(
                _("Enter an amount up to %(most)s.") % {"most": format_money(self.most, self.invoice.currency)}
            )
        return amount


class StatusNoteForm(forms.Form):
    note = forms.CharField(
        label=_("Internal notes"), max_length=500, required=False, widget=inputs.auto_textarea(),
        help_text=_("Only your team sees this."),
    )  # fmt: skip

    def __init__(self, *args: Any, invoice: Invoice | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)


# ------------------------------------------------------------------------------------------------- credit note
class CreditNoteForm(forms.Form):
    reason = forms.ChoiceField(label=_("Reason"), choices=[("", _("Select a reason…")), *CreditReason.choices])
    memo = forms.CharField(
        label=_("Memo"), max_length=1000, required=False, widget=inputs.auto_textarea(),
        help_text=_("Shown on the credit note."),
    )  # fmt: skip
    internal_note = forms.CharField(
        label=_("Internal note"), max_length=1000, required=False, widget=inputs.auto_textarea(),
        help_text=_("Only your team sees this."),
    )  # fmt: skip
    email = forms.BooleanField(label=_("Email the credit note to the customer"), required=False)

    def __init__(self, *args: Any, invoice: Invoice, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["reason"].error_messages["required"] = _("Reason is required.")
        self.fields["email"].label = _("Email the credit note to %(email)s") % {"email": invoice.customer.email}


class CreditLineForm(forms.Form):
    """One invoice line in "Items to credit": ticked, how many, how much (unticked lines are left out)."""

    line = forms.IntegerField(widget=forms.HiddenInput)
    pick = forms.BooleanField(required=False)
    quantity = forms.IntegerField(min_value=1, required=False)
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=ZERO, required=False)

    def __init__(self, *args: Any, line: InvoiceLine, currency: str, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.invoice_line = line
        self.fields["quantity"].max_value = line.quantity
        self.fields["quantity"].widget.attrs.update({"min": "1", "max": str(line.quantity), "class": "el-input"})
        self.fields["amount"].widget = CurrencyInput(currency=currency, attrs={"step": "0.01", "min": "0"})
        self.fields["pick"].widget.attrs["aria-label"] = _("Credit %(item)s") % {"item": line.description}

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        if data.get("line") != self.invoice_line.pk:
            raise forms.ValidationError(_("This item isn't on the invoice."))
        if data.get("pick"):
            if not data.get("quantity"):
                self.add_error("quantity", _("Enter how many to credit."))
            elif data["quantity"] > self.invoice_line.quantity:
                self.add_error("quantity", _("At most %(n)d.") % {"n": self.invoice_line.quantity})
            if data.get("amount") is None:
                self.add_error("amount", _("Enter the amount to credit."))
            elif data["amount"] > self.invoice_line.amount:
                self.add_error("amount", _("At most %(most)s.") % {"most": self.invoice_line.amount})
        return data
