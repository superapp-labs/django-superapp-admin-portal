"""Charts for the overview, made from services/dashboard.py's data with admin_portal's chart components
(``admin_portal.components.charts``: SVG drawn on the server from the theme's tokens, DESIGN_SYSTEM.md §12).

The current period is always the first series (its x labels, its live dot); the compared period is a dashed
``chart-compare`` series of the same length, lined up by position."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.utils.translation import gettext as _

from superapp.apps.admin_portal.components.charts import (
    COLORS,
    BarChart,
    DonutChart,
    Format,
    LineChart,
    MeterChart,
    MetricCard,
    Series,
)
from superapp.apps.admin_portal.ui.dashboard import periods

from .services.dashboard import Metric, Share, Stacked, Today

PALETTE = COLORS[:6]
COMPARE = "chart-compare"
CHART_HEIGHT = 180
CARD_CHART_HEIGHT = 160
# Metrics where going down is good: the change reads green when it falls.
DOWN_IS_GOOD = frozenset({"failed_payments"})


def value_format(kind: str, currency: str) -> Format:
    return Format.currency(currency) if kind == "money" else Format.number()


def x_format(interval: str) -> str:
    return {periods.HOUR: "time", periods.MONTH: "month"}.get(interval, "date")


def today_chart(data: Today) -> LineChart:
    """Gross volume today (solid, ending in a live dot at this hour) against yesterday (dashed), by hour."""
    done = dict(data.points)
    today = [(hour, done.get(hour)) for hour, _total in data.yesterday_points]  # the hours to come are gaps
    return LineChart(
        series=[
            Series(_("Today"), today),
            Series(_("Yesterday"), data.yesterday_points, color=COMPARE, dashed=True),
        ],
        height=CHART_HEIGHT,
        y_format=Format.currency(data.currency),
        x_format="time",
        live=True,
        label=_("Gross volume today, by hour, against yesterday"),
    )


def metric_card(metric: Metric, *, title: Any, info: Any, interval: str, href: str, updated: datetime) -> MetricCard:
    """A metric card: the value, the change from the previous period and the line of both."""
    shown = value_format(metric.kind, metric.currency)
    series = [Series(str(title), metric.points)]
    if metric.compare_points:
        series.append(Series(_("Previous period"), metric.compare_points, color=COMPARE, dashed=True))
    return MetricCard(
        title,
        metric.value,
        shown,
        previous=metric.previous,
        chart=LineChart(
            series=series, height=CARD_CHART_HEIGHT, y_format=shown, x_format=x_format(interval), legend=False,
            y_axis="ends",
        ),
        info=info,
        href=href,
        updated=updated,
        invert=metric.key in DOWN_IS_GOOD,
    )


def methods_chart(data: Stacked, interval: str) -> BarChart:
    """Gross volume per payment method, stacked per bucket."""
    return BarChart(
        categories=data.buckets,
        series=[
            Series(str(label), list(zip(data.buckets, values, strict=True)), color=color)
            for (_key, label, values), color in zip(data.series, PALETTE, strict=False)
        ],
        stacked=True,
        height=CHART_HEIGHT,
        y_format=Format.currency(data.currency),
        x_format=x_format(interval),
        label=_("Gross volume by payment method"),
    )


def methods_meter(data: Share) -> MeterChart:
    return MeterChart(
        segments=[
            (str(label), value, color) for (_key, label, value), color in zip(data.segments, PALETTE, strict=False)
        ],
        value_format=Format.currency(data.currency),
        legend=True,
    )


def payments_breakdown(data: Share) -> MeterChart:
    """Succeeded, uncaptured, refunded and failed amounts as one bar and a row each (the chart colours, in order)."""
    colors = ("chart-1", "chart-2", "chart-3", "chart-4")
    return MeterChart(
        segments=[(str(label), value, color) for (_key, label, value), color in zip(data.segments, colors, strict=False)],
        value_format=Format.currency(data.currency),
        rows=True,
        label=_("Payments in the period by outcome"),
    )


def subscriptions_donut(data: Share) -> DonutChart:
    return DonutChart(
        segments=[
            (str(label), value, color) for (_key, label, value), color in zip(data.segments, PALETTE, strict=False)
        ],
        value_format=Format.number(),
        center_label=_("Subscriptions"),
    )
