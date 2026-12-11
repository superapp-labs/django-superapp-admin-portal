"""The forms around payments: "Create payment" (the add dialog) and the refund dialog's reason."""

from __future__ import annotations

from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _
from unfold.forms import BaseDialogForm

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


class RefundForm(BaseDialogForm):
    """The refund dialog: which payment and why (Stripe asks the same)."""

    form_before_template = "showcase/admin/refund_summary.html"

    reason = forms.ChoiceField(
        label=_("Reason"),
        choices=[
            ("requested_by_customer", _("Requested by customer")),
            ("duplicate", _("Duplicate")),
            ("fraudulent", _("Fraudulent")),
        ],
        initial="requested_by_customer",
        widget=inputs.choice(),
    )

    def get_before_template_context(self, request: Any, object_id: Any = None) -> dict[str, Any]:
        payment = Payment.objects.select_related("customer").filter(pk=object_id).first() if object_id else None
        return {"payment": payment}
