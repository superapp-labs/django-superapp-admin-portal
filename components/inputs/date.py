"""A date: the browser's own date field (its calendar, its keyboard, the reader's date order), in the theme's box.

    due = forms.DateField(widget=DateInput())

The value travels as ISO (2026-01-31), whatever the language shows; DateField reads it.
"""

from __future__ import annotations

from typing import Any

from django import forms

from .base import ThemedWidget

ISO = "%Y-%m-%d"


class DateInput(ThemedWidget, forms.DateInput):
    input_type = "date"
    css_class = "el-input el-date"
    template_name = "components/inputs/date.html"

    def __init__(self, attrs: dict[str, Any] | None = None, format: str | None = None) -> None:  # noqa: A002
        super().__init__(attrs, format=format or ISO)
