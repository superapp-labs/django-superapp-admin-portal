"""The admin's custom inputs (``admin_portal.components.inputs``: currency, radio cards, switch, tags, colour, date
range, ...), with plain Django widgets and fields standing in while a project's admin_portal doesn't have them yet.

Forms ask for an input by its name; the stand-ins take the same data and clean to the same values, so a form works
the same with either."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import Currency


def _inputs() -> Any:
    try:
        from superapp.apps.admin_portal.components import inputs
    except ImportError:
        return None
    return inputs


def available(name: str) -> bool:
    """Whether admin_portal has the input ``name``."""
    module = _inputs()
    return module is not None and hasattr(module, name)


def widget(name: str, fallback: Callable[[], forms.Widget], **kwargs: Any) -> forms.Widget:
    """admin_portal's widget ``name`` made with ``kwargs``, else ``fallback()``."""
    module = _inputs()
    found = getattr(module, name, None) if module is not None else None
    return found(**kwargs) if found is not None else fallback()


# ---------------------------------------------------------------------------------------------------------------------
# Stand-ins


class AmountWithCurrencyWidget(forms.MultiWidget):
    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        amount = forms.NumberInput(attrs={"step": "0.01", "min": "0", "inputmode": "decimal", "class": "el-input"})
        currency = forms.Select(choices=Currency.choices, attrs={"class": "el-select"})
        super().__init__([amount, currency], attrs)

    def decompress(self, value: Any) -> list[Any]:
        return list(split_money(value)) if value else [None, Currency.EUR]


class AmountWithCurrencyField(forms.MultiValueField):
    """An amount and its currency, cleaned to ``(Decimal, "EUR")``."""

    widget = AmountWithCurrencyWidget

    def __init__(self, **kwargs: Any) -> None:
        fields = (
            forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01")),
            forms.ChoiceField(choices=Currency.choices),
        )
        super().__init__(fields, require_all_fields=True, **kwargs)

    def compress(self, data_list: list[Any]) -> tuple[Decimal, str] | None:
        return (data_list[0], data_list[1]) if data_list else None


class DateRangeStandInWidget(forms.MultiWidget):
    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        super().__init__([forms.DateInput(attrs={"type": "date"}), forms.DateInput(attrs={"type": "date"})], attrs)

    def decompress(self, value: Any) -> list[Any]:
        return list(value) if value else [None, None]


class DateRangeStandInField(forms.MultiValueField):
    """A start and an end date, cleaned to ``(start, end)``."""

    widget = DateRangeStandInWidget

    def __init__(self, **kwargs: Any) -> None:
        super().__init__((forms.DateField(), forms.DateField()), require_all_fields=False, **kwargs)

    def compress(self, data_list: list[Any]) -> tuple[date, date] | None:
        if not data_list or not all(data_list):
            return None
        start, end = data_list
        if start > end:
            raise ValidationError(_("The start comes after the end."))
        return start, end


class TagsStandInField(forms.CharField):
    """Words separated by commas, cleaned to a list."""

    def to_python(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return value
        return [tag.strip() for tag in str(value or "").split(",") if tag.strip()]

    def prepare_value(self, value: Any) -> str:
        return ", ".join(value) if isinstance(value, list) else (value or "")

    def validate(self, value: Any) -> None:
        if self.required and not value:
            raise ValidationError(self.error_messages["required"], code="required")


# ---------------------------------------------------------------------------------------------------------------------
# What the forms use


def split_money(value: Any) -> tuple[Decimal | None, str]:
    """``(amount, currency)`` from what a currency amount field cleans to: a pair, a mapping or an object."""
    if value is None:
        return None, Currency.EUR
    if isinstance(value, list | tuple):
        return value[0], value[1]
    if isinstance(value, dict):
        return value.get("amount"), value.get("currency", Currency.EUR)
    return getattr(value, "amount", None), getattr(value, "currency", Currency.EUR)


def currency_amount_field(**kwargs: Any) -> forms.Field:
    module = _inputs()
    field = getattr(module, "CurrencyAmountField", None) if module is not None else None
    if field is not None:
        return field(currencies=Currency.choices, **kwargs)
    return AmountWithCurrencyField(**kwargs)


def date_range_field(**kwargs: Any) -> forms.Field:
    module = _inputs()
    field = getattr(module, "DateRangeField", None) if module is not None else None
    return field(**kwargs) if field is not None else DateRangeStandInField(**kwargs)


def tags_field(**kwargs: Any) -> forms.Field:
    module = _inputs()
    field = getattr(module, "TagsField", None) if module is not None else None
    return field(**kwargs) if field is not None else TagsStandInField(**kwargs)


def switch() -> forms.Widget:
    return widget("SwitchInput", forms.CheckboxInput)


def radio_cards() -> forms.Widget:
    return widget("RadioCards", forms.RadioSelect)


def segmented() -> forms.Widget:
    return widget("SegmentedControl", forms.RadioSelect)


def color() -> forms.Widget:
    return widget("ColorInput", lambda: forms.TextInput(attrs={"type": "color"}))


def search(placeholder: Any = "") -> forms.Widget:
    attrs = {"placeholder": placeholder} if placeholder else {}
    return widget("SearchInput", lambda: forms.TextInput(attrs={"type": "search", **attrs}), attrs=attrs)


def select() -> forms.Widget:
    return widget("SelectInput", forms.Select)


def auto_textarea() -> forms.Widget:
    return widget("AutoTextarea", lambda: forms.Textarea(attrs={"rows": 3}))
