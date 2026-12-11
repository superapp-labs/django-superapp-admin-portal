"""The "New pricing" form: a product and its first price in one step, with the admin's custom inputs."""

from __future__ import annotations

from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

from .. import inputs
from ..models import Interval, Product
from ..models.product import DEFAULT_LABEL_COLOR, hex_color_validator
from ..services import catalogue


class PricingForm(forms.Form):
    name = forms.CharField(
        label=_("Product name"), max_length=120, help_text=_("Customers see it on receipts."), widget=inputs.text()
    )
    description = forms.CharField(label=_("Description"), required=False, max_length=500, widget=inputs.auto_textarea())
    label_color = forms.CharField(
        label=_("Label colour"),
        initial=DEFAULT_LABEL_COLOR,
        validators=[hex_color_validator],
        widget=inputs.color(),
        help_text=_("Marks the product in lists and charts."),
    )
    amount = inputs.currency_amount_field(label=_("Price"))
    interval = forms.ChoiceField(
        label=_("Billing period"), choices=Interval.choices, initial=Interval.MONTH, widget=inputs.radio_cards()
    )
    active = forms.BooleanField(label=_("Available for sale"), required=False, initial=True, widget=inputs.switch())

    def clean_name(self) -> str:
        name = self.cleaned_data["name"].strip()
        if Product.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError(_("A product with this name exists already. Use another name."))
        return name

    def save(self) -> Product:
        amount, currency = inputs.split_money(self.cleaned_data["amount"])
        data: dict[str, Any] = self.cleaned_data
        return catalogue.create_product(
            name=data["name"],
            description=data["description"],
            label_color=data["label_color"],
            active=data["active"],
            amount=amount,
            currency=currency,
            interval=data["interval"],
        )
