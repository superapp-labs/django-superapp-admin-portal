"""The overview (DESIGN_SYSTEM.md §8 Overview): the page paints at once with a skeleton for every module; each module
then loads as its own fragment (views/modules.py). Recommendations are dismissed with a POST."""

from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import messages
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.utils.decorators import method_decorator
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.decorators.http import condition

from superapp.apps.admin_portal.ui.admin import dialog_attrs
from superapp.apps.admin_portal.ui.htmx import is_htmx
from superapp.apps.admin_portal.ui.pages import Action
from superapp.apps.admin_portal.ui.views import UIPage, check

from ..forms.overview import OverviewFilterForm
from ..services import guidance
from ..services.dashboard import METRICS
from .modules import MODULES, fragment_etag, fragment_for, fragment_last_modified

FRAGMENT_MAX_AGE = 30  # seconds the browser keeps a fragment before it asks again (then usually a 304)


class OverviewPage(UIPage):
    title = _("Today")
    permission = "showcase.view_payment"
    template_name = "showcase/overview.html"

    def get_primary_action(self) -> Action | None:
        if not self.request.user.has_perm("showcase.add_payment"):
            return None
        url = reverse("admin:showcase_payment_add")
        return Action(
            _("Create payment"), href=url, icon="plus", variant="primary", kbd="N",
            attrs={**dialog_attrs(url), "data-ui-primary": ""},
        )  # fmt: skip

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        form = OverviewFilterForm(self.request.GET)
        query = form.query()
        user = self.request.user

        def slot(key: str) -> dict[str, Any] | None:
            module = MODULES[key]
            if not user.has_perm(module.permission):
                return None
            url = reverse("admin:showcase_overview_fragment", args=(key,))
            return {"module": module, "url": f"{url}?{query}" if module.filtered else url}

        context.update(
            filter_form=form,
            chips=form.chips(),
            today=slot("today"),
            balance=slot("balance"),
            payouts=slot("payouts"),
            metrics=[s for s in (slot(f"metric-{key}") for key in METRICS) if s],
            methods=slot("methods"),
            method_share=slot("method-share"),
            subscriptions=slot("subscriptions"),
            recent=slot("recent"),
            recommendations=guidance.recommendations_for(self.request.session),
            setup_steps=guidance.setup_steps(),
            payments_url=reverse("admin:showcase_payment_changelist"),
        )
        return context


@method_decorator(condition(etag_func=fragment_etag, last_modified_func=fragment_last_modified), name="get")
class OverviewFragmentView(UIPage):
    """One module of the overview. htmx asks for the fragment alone; opened directly (no JavaScript, a new tab) it is
    a page of its own with the same module."""

    title = _("Overview")
    permission = None  # each module checks its own, in dispatch
    page_template = "showcase/fragment_page.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        fragment = fragment_for(request, kwargs["module"])
        check(request, fragment.module.permission)
        self.fragment = fragment
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        response = super().get(request, *args, **kwargs)
        patch_cache_control(response, private=True, max_age=FRAGMENT_MAX_AGE)
        return response

    def get_title(self) -> Any:
        return self.fragment.module.title

    def get_template_names(self) -> list[str]:
        return [self.fragment.module.template] if is_htmx(self.request) else [self.page_template]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        if is_htmx(self.request):  # the fragment alone: no page around it, no sidebar to build
            return {"view": self, "request": self.request, **self.fragment.context()}
        context = super().get_context_data(**kwargs)
        context.update(self.fragment.context(), overview_url=reverse("admin:showcase_overview"))
        return context


class DismissForm(forms.Form):
    recommendation = forms.ChoiceField(choices=[(key, key) for key in guidance.RECOMMENDATION_KEYS])


class DismissRecommendationView(View):
    """Hide a recommendation for this person (their session); htmx removes its card, a plain POST goes back."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        check(request, "showcase.view_payment")
        form = DismissForm(request.POST)
        if not form.is_valid():
            return HttpResponseBadRequest()
        guidance.dismiss(request.session, form.cleaned_data["recommendation"])
        messages.success(request, gettext("Recommendation dismissed"))
        if is_htmx(request):
            return HttpResponse("")
        return HttpResponseRedirect(reverse("admin:showcase_overview"))
