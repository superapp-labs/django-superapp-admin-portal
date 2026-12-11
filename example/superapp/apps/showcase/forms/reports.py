"""The report's filters (?period_0=&period_1=&group=&q=): a date range, how to group it and a customer search."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui.dashboard import periods

from .. import inputs

GROUPS = [(periods.DAY, _("Daily")), (periods.WEEK, _("Weekly")), (periods.MONTH, _("Monthly"))]
DEFAULT_DAYS = 30
MAX_DAYS = 366


class ReportsFilterForm(forms.Form):
    period = inputs.date_range_field(label=_("Date range"), required=False)
    group = forms.ChoiceField(
        label=_("Group by"), choices=GROUPS, required=False, initial=periods.DAY, widget=inputs.segmented()
    )
    q = forms.CharField(label=_("Customer"), required=False, max_length=120, widget=inputs.search(_("Search by email")))

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        start, end = self.default_period()
        chosen = cleaned.get("period")
        if chosen:
            start, end = chosen
            if (end - start).days > MAX_DAYS:
                self.add_error("period", _("Choose at most a year."))
        cleaned["start"], cleaned["end"] = start, end
        cleaned["group"] = cleaned.get("group") or periods.DAY
        return cleaned

    @staticmethod
    def default_period() -> tuple[date, date]:
        today = timezone.localdate()
        return today - timedelta(days=DEFAULT_DAYS - 1), today
