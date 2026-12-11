"""A native select in the theme's box, with its chevron: the browser's own list (on a phone, its wheel), for short
fixed lists. Long or searchable lists: ui.widgets.Combo (the theme turns every other select into one).

    country = forms.ChoiceField(choices=COUNTRIES, widget=SelectInput())
"""

from __future__ import annotations

from typing import Any

from django import forms

from .base import ThemedWidget


class SelectInput(ThemedWidget, forms.Select):
    css_class = "el-native-select"
    template_name = "components/inputs/select.html"

    def __init__(self, attrs: dict[str, Any] | None = None, choices: Any = ()) -> None:
        super().__init__({**(attrs or {}), "data-no-combo": ""}, choices)
