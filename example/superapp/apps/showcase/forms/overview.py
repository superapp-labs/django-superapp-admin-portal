"""The overview's filters: date range, interval and comparison, read from the URL (?range=&interval=&compare=)."""

from __future__ import annotations

from typing import Any

from django import forms
from django.http import QueryDict
from django.utils.translation import gettext_lazy as _

from ..services import periods
from ..services.periods import Window

RANGES = [
    (periods.TODAY, _("Today")),
    (periods.LAST_7_DAYS, _("Last 7 days")),
    (periods.LAST_4_WEEKS, _("Last 4 weeks")),
    (periods.LAST_3_MONTHS, _("Last 3 months")),
    (periods.MONTH_TO_DATE, _("Month to date")),
    (periods.YEAR_TO_DATE, _("Year to date")),
]
INTERVALS = [
    (periods.HOUR, _("Hourly")),
    (periods.DAY, _("Daily")),
    (periods.WEEK, _("Weekly")),
    (periods.MONTH, _("Monthly")),
]
COMPARISONS = [
    (periods.PREVIOUS_PERIOD, _("Previous period")),
    (periods.PREVIOUS_YEAR, _("Previous year")),
    (periods.NO_COMPARISON, _("No comparison")),
]
DEFAULTS = {"range": periods.LAST_7_DAYS, "interval": periods.DAY, "compare": periods.PREVIOUS_PERIOD}
# The intervals each range can be shown in: never one bucket only, never hundreds.
ALLOWED_INTERVALS = {
    periods.TODAY: (periods.HOUR,),
    periods.LAST_7_DAYS: (periods.DAY,),
    periods.LAST_4_WEEKS: (periods.DAY, periods.WEEK),
    periods.LAST_3_MONTHS: (periods.DAY, periods.WEEK, periods.MONTH),
    periods.MONTH_TO_DATE: (periods.DAY, periods.WEEK),
    periods.YEAR_TO_DATE: (periods.DAY, periods.WEEK, periods.MONTH),
}


class OverviewFilterForm(forms.Form):
    """Unknown or missing values fall back to the defaults, so every URL shows something sensible."""

    range = forms.ChoiceField(label=_("Date range"), choices=RANGES, required=False)
    interval = forms.ChoiceField(label=_("Interval"), choices=INTERVALS, required=False)
    compare = forms.ChoiceField(label=_("Compare"), choices=COMPARISONS, required=False)

    def __init__(self, data: QueryDict | dict[str, Any] | None = None, **kwargs: Any) -> None:
        known = {name: (data or {}).get(name) for name in DEFAULTS}
        cleaned_input = {name: value for name, value in known.items() if value}
        super().__init__({**DEFAULTS, **cleaned_input}, **kwargs)

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        range_key = cleaned.get("range") or DEFAULTS["range"]
        allowed = ALLOWED_INTERVALS[range_key]
        if cleaned.get("interval") not in allowed:
            cleaned["interval"] = periods.DAY if periods.DAY in allowed else allowed[0]
        cleaned["range"] = range_key
        cleaned["compare"] = cleaned.get("compare") or DEFAULTS["compare"]
        return cleaned

    @property
    def values(self) -> dict[str, str]:
        """The filters in force: what the person chose where valid, the defaults elsewhere."""
        if not self.is_valid():
            valid = {name: value for name, value in self.data.items() if name not in self.errors}
            return {**DEFAULTS, **{k: v for k, v in valid.items() if k in DEFAULTS}}
        return {name: self.cleaned_data[name] for name in DEFAULTS}

    def window(self) -> Window:
        chosen = self.values
        return periods.window_for(chosen["range"], chosen["interval"], chosen["compare"])

    def query(self, **changes: str) -> str:
        """The URL query of these filters with ``changes`` (a chip's options link to these)."""
        params = QueryDict(mutable=True)
        params.update({**self.values, **changes})
        return params.urlencode()

    def chips(self) -> list[dict[str, Any]]:
        """The filter chips: label, the chosen option's label, and every option with its link."""
        chosen = self.values
        allowed_intervals = ALLOWED_INTERVALS[chosen["range"]]
        made = []
        for name, choices, label in (
            ("range", RANGES, _("Date range")),
            ("interval", [c for c in INTERVALS if c[0] in allowed_intervals], ""),
            ("compare", COMPARISONS, _("Compare")),
        ):
            options = []
            for value, text in choices:
                changes = {name: value}
                if name == "range":  # the interval follows the range when it doesn't fit it
                    fits = ALLOWED_INTERVALS[value]
                    changes["interval"] = chosen["interval"] if chosen["interval"] in fits else fits[0]
                    if periods.DAY in fits and chosen["interval"] not in fits:
                        changes["interval"] = periods.DAY
                options.append({"label": text, "query": self.query(**changes), "current": value == chosen[name]})
            current = next((text for value, text in choices if value == chosen[name]), "")
            made.append({"name": name, "label": label, "value": current, "options": options})
        return made
