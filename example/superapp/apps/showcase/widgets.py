"""The showcase's dashboard widgets (admin_portal's ui/dashboard, README.md "Dashboards"), on the overview's "Your
overview" (views/overview.py): the metric cards, the period's charts and a few lists, each computed with one aggregate
query (services/dashboard.py) and kept in the cache version of the showcase's data (services/cache.py), so a save
shows at once. Registered from apps.py's ready()."""

from __future__ import annotations

from typing import Any

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui.dashboard import WidgetQuery, register_widget

from . import charts
from .models import PaymentSettings
from .services import dashboard
from .services.cache import data_version

PAGE = "showcase"
PAYMENTS, CUSTOMERS, BILLING = _("Payments"), _("Customers"), _("Billing")
# Where each metric sits in the catalogue, and the ones a new person sees.
METRIC_GROUPS = {"new_customers": CUSTOMERS, "mrr": BILLING}
DEFAULTS = {
    "gross_volume", "net_volume", "successful_payments", "new_customers", "failed_payments", "mrr", "methods",
    "recent_payments",
}  # fmt: skip


def currency() -> str:
    return PaymentSettings.load().default_currency


def _flat(metric: dashboard.Metric) -> bool:
    """Nothing in the window nor in the period it is compared with: "No data"."""
    return not any(y for _x, y in metric.points) and not any(y for _x, y in metric.compare_points)


def _metric(spec: dashboard.MetricSpec) -> None:
    def compute(query: WidgetQuery) -> dashboard.Metric:
        return spec.compute(query.window, currency())

    def render(data: dashboard.Metric, query: WidgetQuery) -> Any:
        return charts.metric_card(
            data, title=spec.title, info=spec.info, interval=query.window.interval, href=reverse(spec.list_url),
            updated=query.updated,
        )  # fmt: skip

    register_widget(
        spec.key, spec.title, page=PAGE, group=METRIC_GROUPS.get(spec.key, PAYMENTS), kind="metric", span=2,
        compute=compute, render=render, empty=_flat, permission=spec.permission, info=spec.info, href=spec.list_url,
        default=spec.key in DEFAULTS, version=data_version,
    )  # fmt: skip


def register() -> None:
    for spec in dashboard.METRICS.values():
        _metric(spec)
    common: dict[str, Any] = {"page": PAGE, "version": data_version}
    register_widget(
        "methods", _("Payments by method"), group=PAYMENTS, kind="chart", span=3, default=True,
        compute=lambda q: dashboard.payments_by_method(q.window, currency()),
        render=lambda data, q: charts.methods_chart(data, q.window.interval),
        empty=lambda data: not any(any(values) for _key, _label, values in data.series),
        permission="showcase.view_payment", info=_("Gross volume per payment method, in each interval."),
        href="admin:showcase_payment_changelist", **common,
    )  # fmt: skip
    register_widget(
        "method_share", _("Payment methods"), group=PAYMENTS, kind="chart", span=3,
        compute=lambda q: dashboard.method_share(q.window, currency()),
        render=lambda data, q: charts.methods_meter(data), empty=lambda data: not data.total,
        permission="showcase.view_payment", info=_("Each payment method's share of gross volume."),
        href="admin:showcase_payment_changelist", **common,
    )  # fmt: skip
    register_widget(
        "recent_payments", _("Recent payments"), group=PAYMENTS, kind="list", span=3, default=True, filtered=False,
        compute=lambda q: dashboard.recent_payments(currency()), template="showcase/widgets/recent_payments.html",
        permission="showcase.view_payment", href="admin:showcase_payment_changelist", **common,
    )  # fmt: skip
    register_widget(
        "payouts", _("Payouts"), group=PAYMENTS, kind="list", span=3, filtered=False,
        compute=lambda q: dashboard.payouts(currency()), template="showcase/widgets/payouts.html",
        empty=lambda data: not data.upcoming and not data.recent,
        permission="showcase.view_payout", href="admin:showcase_payout_changelist", **common,
    )  # fmt: skip
    register_widget(
        "top_customers", _("Top customers by spend"), group=CUSTOMERS, kind="list", span=3,
        compute=lambda q: dashboard.top_customers(q.window, currency()), template="showcase/widgets/top_customers.html",
        permission=("showcase.view_payment", "showcase.view_customer"), info=_("Captured payments in the period."),
        href="admin:showcase_customer_changelist", **common,
    )  # fmt: skip
    register_widget(
        "subscriptions", _("Subscriptions"), group=BILLING, kind="chart", span=3, filtered=False,
        compute=lambda q: dashboard.subscription_statuses(currency()),
        render=lambda data, q: charts.subscriptions_donut(data), empty=lambda data: not data.total,
        permission="showcase.view_subscription", info=_("Subscriptions in each status today."),
        href="admin:showcase_subscription_changelist", **common,
    )  # fmt: skip
    register_widget(
        "outstanding_invoices", _("Outstanding invoices"), group=BILLING, kind="list", span=3, filtered=False,
        compute=lambda q: dashboard.outstanding_invoices(currency()),
        template="showcase/widgets/outstanding_invoices.html", empty=lambda data: not data.count,
        permission="showcase.view_invoice", info=_("Open invoices by how many days they are overdue."),
        href="admin:showcase_invoice_changelist", **common,
    )  # fmt: skip
