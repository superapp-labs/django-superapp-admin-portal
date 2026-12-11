"""The forms around payments: "Create payment" (the add dialog), the refund dialog and the cancel dialog."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

from .. import inputs
from ..models import Customer, Payment, PaymentMethod
from ..services import payments


class CreatePaymentForm(forms.Form):
    """A payment taken by hand (a phone order); the admin's add dialog (``ui_add_form``)."""

    customer = forms.ModelChoiceField(
        label=_("Customer"), queryset=Customer.objects.only("pk", "name", "email"), widget=inputs.choice()
    )
    amount = inputs.currency_amount_field(label=_("Amount"))
    method = forms.ChoiceField(
        label=_("Payment method"),
        choices=PaymentMethod.choices,
        initial=PaymentMethod.CARD,
        widget=inputs.radio_cards(),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        max_length=200,
        help_text=_("Shown to the customer on their receipt."),
        widget=inputs.auto_textarea(),
    )

    def __init__(self, *args: Any, request: Any = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.request = request

    def save(self) -> Payment:
        amount, currency = inputs.split_money(self.cleaned_data["amount"])
        return payments.create_payment(
            customer=self.cleaned_data["customer"],
            amount=amount,
            currency=currency,
            method=self.cleaned_data["method"],
            description=self.cleaned_data["description"],
            request=self.request,
        )


class ReasonForm(forms.Form):
    """A reason from a list, and a note that "Other" needs (Stripe asks the same): checked here, not only in the page."""

    reasons: dict[str, Any] = {}
    note = forms.CharField(
        label=_("Note"),
        required=False,
        max_length=500,
        help_text=_("Say why, for your team: the customer doesn't see it."),
        widget=inputs.auto_textarea(),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["reason"] = forms.ChoiceField(
            label=_("Reason"), choices=[("", _("Select a reason")), *self.reasons.items()], widget=inputs.choice()
        )
        self.order_fields([name for name in self.fields if name != "note"] + ["note"])
        self.fields["note"].ui_show_when = ("reason", "other")

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        if data.get("reason") == "other" and not data.get("note"):
            self.add_error("note", _("Add a note to say why."))
        return data


class RefundForm(ReasonForm):
    """The refund dialog: how much (all that is left, by default: lower it for a partial refund) and why."""

    reasons = payments.REFUND_REASONS

    def __init__(self, *args: Any, payment: Payment, **kwargs: Any) -> None:
        self.payment = payment
        left = payment.amount - payment.amount_refunded
        super().__init__(*args, initial={"amount": left, **kwargs.pop("initial", {})}, **kwargs)
        self.fields["amount"] = forms.DecimalField(
            label=_("Refund"),
            max_digits=12,
            decimal_places=2,
            min_value=Decimal("0.01"),
            max_value=left,
            help_text=_("Defaults to all that is left to refund. Enter less for a partial refund."),
            widget=inputs.widget("CurrencyInput", lambda: forms.NumberInput(attrs={"step": "0.01"}),
                                 currency=payment.currency),
        )  # fmt: skip
        self.order_fields(["amount", "reason", "note"])

    def save(self, request: Any) -> Payment:
        data = self.cleaned_data
        return payments.refund(self.payment.pk, amount=data["amount"], reason=data["reason"], note=data["note"],
                               request=request)  # fmt: skip


class CancelPaymentForm(ReasonForm):
    """Cancelling an uncaptured payment: why (the hold on the card is released)."""

    reasons = payments.CANCEL_REASONS

    def __init__(self, *args: Any, payment: Payment, **kwargs: Any) -> None:
        self.payment = payment
        super().__init__(*args, **kwargs)

    def save(self, request: Any) -> Payment:
        data = self.cleaned_data
        return payments.cancel(self.payment.pk, reason=data["reason"], note=data["note"], request=request)
