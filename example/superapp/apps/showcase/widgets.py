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
# Where each metric sits in the catalogue.
METRIC_GROUPS = {"new_customers": CUSTOMERS, "mrr": BILLING}
# A new person's dashboard, in this order (payments.md "Your overview": three rows of three, then two halves).
DEFAULTS = (
    "payments", "gross_volume", "net_volume",
    "failed_payment_list", "new_customers", "top_customers",
    "methods", "recent_payments",
)  # fmt: skip


def currency() -> str:
    return PaymentSettings.load().default_currency


def _flat(metric: dashboard.Metric) -> bool:
    """Nothing in the window nor in the period it is compared with: "No data"."""
    return not any(y for _x, y in metric.points) and not any(y for _x, y in metric.compare_points)


def _add(slug: str, title: Any, **options: Any) -> None:
    register_widget(slug, title, page=PAGE, version=data_version, default=slug in DEFAULTS, **options)


def _failed_payments_url(query: WidgetQuery) -> str:
    """The payments list showing the failed ones."""
    return reverse("admin:showcase_payment_changelist") + "?status__exact=failed"


def _metric(spec: dashboard.MetricSpec) -> None:
    def compute(query: WidgetQuery) -> dashboard.Metric:
        return spec.compute(query.window, currency())

    def render(data: dashboard.Metric, query: WidgetQuery) -> Any:
        return charts.metric_card(
            data, title=spec.title, info=spec.info, interval=query.window.interval, href=reverse(spec.list_url),
            updated=query.updated,
        )  # fmt: skip

    _add(
        spec.key, spec.title, group=METRIC_GROUPS.get(spec.key, PAYMENTS), kind="metric", span=2, compute=compute,
        render=render, empty=_flat, permission=spec.permission, info=spec.info, href=spec.list_url,
    )  # fmt: skip


def register() -> None:
    """Every widget, the defaults first in their order (a new person's dashboard and the catalogue follow it)."""
    metrics = dashboard.METRICS
    _add(
        "payments", _("Payments"), group=PAYMENTS, kind="chart", span=2,
        compute=lambda q: dashboard.payment_breakdown(q.window, currency()),
        render=lambda data, q: charts.payments_breakdown(data), empty=lambda data: not data.total,
        permission="showcase.view_payment", info=_("What the period's payments came to, by outcome."),
        href="admin:showcase_payment_changelist",
    )  # fmt: skip
    _metric(metrics["gross_volume"])
    _metric(metrics["net_volume"])
    _add(
        "failed_payment_list", _("Latest failed payments"), group=PAYMENTS, kind="list", span=2,
        compute=lambda q: dashboard.failed_payment_list(q.window), template="showcase/widgets/payment_rows.html",
        permission="showcase.view_payment", href=_failed_payments_url,
    )  # fmt: skip
    _metric(metrics["new_customers"])
    _add(
        "top_customers", _("Top customers by spend"), group=CUSTOMERS, kind="list", span=2,
        compute=lambda q: dashboard.top_customers(q.window, currency()), template="showcase/widgets/top_customers.html",
        permission=("showcase.view_payment", "showcase.view_customer"), info=_("Captured payments in the period."),
        href="admin:showcase_customer_changelist",
    )  # fmt: skip
    _add(
        "methods", _("Payments by method"), group=PAYMENTS, kind="chart", span=3,
        compute=lambda q: dashboard.payments_by_method(q.window, currency()),
        render=lambda data, q: charts.methods_chart(data, q.window.interval),
        empty=lambda data: not any(any(values) for _key, _label, values in data.series),
        permission="showcase.view_payment", info=_("Gross volume per payment method, in each interval."),
        href="admin:showcase_payment_changelist",
    )  # fmt: skip
    _add(
        "recent_payments", _("Recent payments"), group=PAYMENTS, kind="list", span=3, filtered=False,
        compute=lambda q: dashboard.recent_payments(currency()), template="showcase/widgets/payment_rows.html",
        permission="showcase.view_payment", href="admin:showcase_payment_changelist",
    )  # fmt: skip
    for key, spec in metrics.items():
        if key not in DEFAULTS:
            _metric(spec)
    _add(
        "method_share", _("Payment methods"), group=PAYMENTS, kind="chart", span=3,
        compute=lambda q: dashboard.method_share(q.window, currency()),
        render=lambda data, q: charts.methods_meter(data), empty=lambda data: not data.total,
        permission="showcase.view_payment", info=_("Each payment method's share of gross volume."),
        href="admin:showcase_payment_changelist",
    )  # fmt: skip
    _add(
        "payouts", _("Payouts"), group=PAYMENTS, kind="list", span=3, filtered=False,
        compute=lambda q: dashboard.payouts(currency()), template="showcase/widgets/payouts.html",
        empty=lambda data: not data.upcoming and not data.recent,
        permission="showcase.view_payout", href="admin:showcase_payout_changelist",
    )  # fmt: skip
    _add(
        "subscriptions", _("Subscriptions"), group=BILLING, kind="chart", span=3, filtered=False,
        compute=lambda q: dashboard.subscription_statuses(currency()),
        render=lambda data, q: charts.subscriptions_donut(data), empty=lambda data: not data.total,
        permission="showcase.view_subscription", info=_("Subscriptions in each status today."),
        href="admin:showcase_subscription_changelist",
    )  # fmt: skip
    _add(
        "outstanding_invoices", _("Outstanding invoices"), group=BILLING, kind="list", span=3, filtered=False,
        compute=lambda q: dashboard.outstanding_invoices(currency()),
        template="showcase/widgets/outstanding_invoices.html", empty=lambda data: not data.count,
        permission="showcase.view_invoice", info=_("Open invoices by how many days they are overdue."),
        href="admin:showcase_invoice_changelist",
    )  # fmt: skip
