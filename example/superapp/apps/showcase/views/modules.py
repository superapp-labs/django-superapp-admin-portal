"""The overview's "Today" strip (DESIGN_SYSTEM.md §19): today's gross volume and the balance, each a fragment of its
own, loaded after the page, computed with one aggregate query, cached per permissions in the data's cache version,
and answered with an ETag and Last-Modified so a repeat is a 304. "Your overview" below them is the dashboard of
widgets (widgets.py, admin_portal's ui/dashboard)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.http import Http404, HttpRequest
from django.utils import timezone, translation
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui.dashboard.periods import HOUR, bucket_start
from superapp.apps.admin_portal.ui.htmx import is_htmx

from .. import charts
from ..models import PaymentSettings
from ..services import dashboard
from ..services.cache import cached, data_version, fingerprint, last_changed


@dataclass(frozen=True)
class Module:
    """One module: what it needs, how it is computed and drawn, and the skeleton shown while it loads."""

    key: str
    title: Any
    template: str
    permission: str
    compute: Callable[[str], Any]
    chart: Callable[[Any], Any] | None = None
    skeleton: str = "showcase/skeletons/rail.html"  # drawn while it loads, the module's final size


MODULES: dict[str, Module] = {
    module.key: module
    for module in (
        Module(
            "today", _("Today"), "showcase/fragments/today.html", "showcase.view_payment", dashboard.today,
            chart=charts.today_chart, skeleton="showcase/skeletons/today.html",
        ),
        Module("balance", _("Balance"), "showcase/fragments/balance.html", "showcase.view_payment", dashboard.balance),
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
    """One module for one request: its cache key, ETag, Last-Modified, data and chart. Both modules move with the
    hour (today's chart, the settling balance)."""

    def __init__(self, request: HttpRequest, module: Module) -> None:
        self.request = request
        self.module = module
        self.currency = default_currency()
        self.now = timezone.localtime()

    def _time_key(self) -> datetime:
        return bucket_start(self.now, HOUR)

    def cache_key(self) -> str:
        return ":".join((
            self.module.key, permission_key(self.request.user), self.currency,
            timezone.get_current_timezone_name(), f"{self._time_key():%Y%m%d%H}",
        ))  # fmt: skip

    def etag(self) -> str:
        page = "fragment" if is_htmx(self.request) else "page"
        return fingerprint(self.cache_key(), data_version(), translation.get_language(), page)

    def last_modified(self) -> datetime:
        return max(last_changed(), self._time_key().replace(microsecond=0))

    def data(self) -> Any:
        return cached(self.cache_key(), lambda: self.module.compute(self.currency))

    def context(self) -> dict[str, Any]:
        data = self.data()
        chart = self.module.chart(data) if self.module.chart else None
        return {"module": self.module, "data": data, "chart": chart}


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
