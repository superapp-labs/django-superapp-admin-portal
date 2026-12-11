"""Reports: the payments of a date range, grouped by day, week or month, as a chart and a table."""

from __future__ import annotations

from typing import Any

from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.components.charts import AreaChart, Format, Series
from superapp.apps.admin_portal.ui.views import UIPage

from ..charts import x_format
from ..forms.reports import ReportsFilterForm
from ..services.reports import payments_report
from .modules import default_currency


class ReportsPage(UIPage):
    title = _("Reports")
    summary = _("Gross volume, refunds, fees and net volume of captured payments.")
    permission = "showcase.view_payment"
    template_name = "showcase/reports.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        start, end = ReportsFilterForm.default_period()
        form = ReportsFilterForm(self.request.GET or None, initial={"period": (start, end), "group": "day"})
        group, customer = "day", ""
        if form.is_bound and form.is_valid():
            start, end = form.cleaned_data["start"], form.cleaned_data["end"]
            group, customer = form.cleaned_data["group"], form.cleaned_data["q"]
        report = payments_report(start, end, group, default_currency(), customer)
        chart = AreaChart(
            series=[Series(_("Net volume"), [(row.bucket, row.net) for row in report.rows])],
            y_format=Format.currency(report.currency),
            x_format=x_format(group),
            height=220,
            label=_("Net volume of the chosen period"),
        )
        context.update(form=form, report=report, chart=chart, start=start, end=end)
        return context
