"""The overview's modules (DESIGN_SYSTEM.md §19): each one a fragment of its own, loaded after the page, computed
with one aggregate query, cached per permissions and filters in the data's cache version, and answered with an
ETag and Last-Modified so a repeat is a 304."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.http import Http404, HttpRequest
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui.htmx import is_htmx

from .. import charts
from ..forms.overview import OverviewFilterForm
from ..models import PaymentSettings
from ..services import dashboard
from ..services.cache import cached, data_version, fingerprint, last_changed
from ..services.periods import HOUR, Window, bucket_start, local_midnight


@dataclass(frozen=True)
class Module:
    """One module: what it needs, how it is computed and drawn, and the skeleton shown while it loads."""

    key: str
    title: Any
    template: str
    permission: str
    compute: Callable[[Window, str], Any]
    filtered: bool = False  # it follows the date range, interval and comparison
    hourly: bool = False  # it changes with the hour (today's chart, the settling balance)
    skeleton: str = "showcase/skeletons/rail.html"  # drawn while it loads, the module's final size


MODULES: dict[str, Module] = {
    module.key: module
    for module in (
        Module(
            "today", _("Today"), "showcase/fragments/today.html", "showcase.view_payment",
            lambda window, currency: dashboard.today(currency), hourly=True, skeleton="showcase/skeletons/today.html",
        ),
        Module(
            "balance", _("Balance"), "showcase/fragments/balance.html", "showcase.view_payment",
            lambda window, currency: dashboard.balance(currency), hourly=True,
        ),
        Module(
            "payouts", _("Payouts"), "showcase/fragments/payouts.html", "showcase.view_payout",
            lambda window, currency: dashboard.payouts(currency),
        ),
        *(
            Module(
                f"metric-{spec.key}", spec.title, "showcase/fragments/metric.html", spec.permission,
                spec.compute, filtered=True, skeleton="showcase/skeletons/metric.html",
            )
            for spec in dashboard.METRICS.values()
        ),
        Module(
            "methods", _("Payments by method"), "showcase/fragments/methods.html", "showcase.view_payment",
            lambda window, currency: dashboard.payments_by_method(window, currency), filtered=True,
            skeleton="showcase/skeletons/bars.html",
        ),
        Module(
            "method-share", _("Payment methods"), "showcase/fragments/method_share.html", "showcase.view_payment",
            lambda window, currency: dashboard.method_share(window, currency), filtered=True,
            skeleton="showcase/skeletons/meter.html",
        ),
        Module(
            "subscriptions", _("Subscriptions"), "showcase/fragments/subscriptions.html",
            "showcase.view_subscription", lambda window, currency: dashboard.subscription_statuses(currency),
            skeleton="showcase/skeletons/donut.html",
        ),
        Module(
            "recent", _("Recent payments"), "showcase/fragments/recent_payments.html", "showcase.view_payment",
            lambda window, currency: dashboard.recent_payments(currency),
            skeleton="showcase/skeletons/table.html",
        ),
    )
}  # fmt: skip


def module_or_404(key: str) -> Module:
    try:
        return MODULES[key]
    except KeyError as missing:
        raise Http404 from missing


def default_currency() -> str:
    return PaymentSettings.load().default_currency


def permission_key(user: Any) -> str:
    """What the user may see of the showcase, for cache keys (their permissions are cached on them already)."""
    if user.is_superuser:
        return "superuser"
    return fingerprint(*sorted(p for p in user.get_all_permissions() if p.startswith("showcase.")))


class Fragment:
    """One module for one request: its filters, cache key, ETag, Last-Modified, data and charts."""

    def __init__(self, request: HttpRequest, module: Module) -> None:
        self.request = request
        self.module = module
        self.form = OverviewFilterForm(request.GET)
        self.filters = self.form.values
        self.window = self.form.window()
        self.currency = default_currency()
        self.now = timezone.localtime()

    def _time_key(self) -> datetime:
        """The moment the module's numbers last moved by time alone: the hour or the day."""
        hourly = self.module.hourly or (self.module.filtered and self.window.interval == HOUR)
        return bucket_start(self.now, HOUR) if hourly else local_midnight(self.now.date())

    def cache_key(self) -> str:
        window = self.window.key() if self.module.filtered else "-"
        return ":".join((
            self.module.key, permission_key(self.request.user), window, self.currency,
            timezone.get_current_timezone_name(), f"{self._time_key():%Y%m%d%H}",
        ))  # fmt: skip

    def etag(self) -> str:
        page = "fragment" if is_htmx(self.request) else "page"
        return fingerprint(self.cache_key(), data_version(), translation.get_language(), page)

    def last_modified(self) -> datetime:
        return max(last_changed(), self._time_key().replace(microsecond=0))

    def data(self) -> Any:
        return cached(self.cache_key(), lambda: self.module.compute(self.window, self.currency))

    def context(self) -> dict[str, Any]:
        data = self.data()
        return {"module": self.module, "data": data, "chart": self._chart(data), "filters": self.filters}

    def _chart(self, data: Any) -> Any:
        key = self.module.key
        if key == "today":
            return charts.today_chart(data)
        if key.startswith("metric-"):
            spec = dashboard.METRICS[key.removeprefix("metric-")]
            return charts.metric_card(
                data,
                title=spec.title,
                info=spec.info,
                interval=self.window.interval,
                href=reverse(spec.list_url),
                updated=self.now,
            )
        if key == "methods":
            return charts.methods_chart(data, self.window.interval)
        if key == "method-share":
            return charts.methods_meter(data)
        if key == "subscriptions":
            return charts.subscriptions_donut(data)
        return None


def fragment_for(request: HttpRequest, key: str) -> Fragment:
    """The request's fragment, made once (the ETag, Last-Modified and the view share it)."""
    made = getattr(request, "_showcase_fragment", None)
    if made is None or made.module.key != key:
        made = Fragment(request, module_or_404(key))
        request._showcase_fragment = made  # type: ignore[attr-defined]
    return made


def fragment_etag(request: HttpRequest, module: str) -> str:
    return fragment_for(request, module).etag()


def fragment_last_modified(request: HttpRequest, module: str) -> datetime:
    return fragment_for(request, module).last_modified()
