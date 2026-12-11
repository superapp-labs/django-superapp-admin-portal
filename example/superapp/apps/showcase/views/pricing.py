"""New pricing: a product and its first price in one form (the admin's custom inputs in a page of our own)."""

from __future__ import annotations

from typing import Any

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui import crumbs
from superapp.apps.admin_portal.ui.pages import Crumb
from superapp.apps.admin_portal.ui.views import UIFormPage

from ..forms.pricing import PricingForm


class PricingPage(UIFormPage):
    title = _("New pricing")
    summary = _("Add a product and the price customers pay for it.")
    permission = ["showcase.add_product", "showcase.add_price"]
    template_name = "showcase/pricing.html"
    form_class = PricingForm
    success_message = _("Product added")

    def get_breadcrumbs(self) -> list[Crumb]:
        from superapp.apps.admin_portal.sites import superapp_admin_site  # noqa: PLC0415

        from ..models import Product  # noqa: PLC0415

        return [crumbs.list_crumb(superapp_admin_site._registry[Product], self.request, filters=False)]

    def form_valid(self, form: PricingForm) -> Any:
        self.product = form.save()
        return super().form_valid(form)

    def get_success_url(self) -> str:
        return reverse("admin:showcase_product_change", args=(self.product.pk,))
