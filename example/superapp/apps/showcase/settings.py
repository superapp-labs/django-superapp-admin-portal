"""The showcase plugs itself into the project (django-superapp): INSTALLED_APPS and its sidebar, grouped like
Stripe's: the everyday pages on top without a heading, then Billing and Reporting."""

from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.sidebar import add_sidebar_item, allowed, register_sidebar_group


def extend_superapp_settings(main_settings):
    main_settings["INSTALLED_APPS"] += ["superapp.apps.showcase"]
    # How admin_portal's record pages write an amount with its currency ("€13,672.76 EUR").
    main_settings.setdefault("SUPERAPP_MONEY_FORMAT", "superapp.apps.showcase.services.money.money_text")
    _sidebar(main_settings)


def _sidebar(main_settings):
    register_sidebar_group(main_settings, "showcase", "", order=5)
    register_sidebar_group(main_settings, "billing", _("Billing"), order=6)
    register_sidebar_group(main_settings, "reporting", _("Reporting"), order=7)

    add_sidebar_item(main_settings, "showcase", {
        "title": _("Overview"),
        "icon": "home",
        "link": reverse_lazy("admin:showcase_overview"),
        # Its own page only: unfold marks a link active on every address it is part of (all of /showcase/...).
        "active": lambda request: request.path == reverse("admin:showcase_overview"),
        "permission": allowed("showcase.view_payment"),
        "active": "superapp.apps.showcase.sidebar.on_overview",
    }, order=10)  # fmt: skip
    # Stripe's Transactions: Payments, with Payouts as its second tab (the admins' ui_section); current on both.
    add_sidebar_item(main_settings, "showcase", {
        "title": _("Transactions"),
        "icon": "transfer",
        "link": reverse_lazy("admin:showcase_payment_changelist"),
        "permission": allowed("showcase.view_payment"),
        "active": "superapp.apps.showcase.sidebar.in_transactions",
        "count": "superapp.apps.showcase.sidebar.payments_needing_attention",
    }, order=20)  # fmt: skip
    add_sidebar_item(main_settings, "showcase", {
        "title": _("Customers"),
        "icon": "group",
        "link": reverse_lazy("admin:showcase_customer_changelist"),
        "permission": allowed("showcase.view_customer"),
    }, order=40)  # fmt: skip
    add_sidebar_item(main_settings, "showcase", {
        "title": _("Product catalogue"),
        "icon": "inventory",
        "items": [
            {
                "title": _("Products"),
                "order": 10,
                "link": reverse_lazy("admin:showcase_product_changelist"),
                "permission": allowed("showcase.view_product"),
            },
            {
                "title": _("Prices"),
                "order": 20,
                "link": reverse_lazy("admin:showcase_price_changelist"),
                "permission": allowed("showcase.view_price"),
            },
            {
                "title": _("Collections"),
                "order": 25,
                "link": reverse_lazy("admin:showcase_collection_changelist"),
                "permission": allowed("showcase.view_collection"),
            },
            {
                "title": _("New pricing"),
                "order": 30,
                "link": reverse_lazy("admin:showcase_pricing"),
                "permission": allowed("showcase.add_product", "showcase.add_price"),
            },
        ],
    }, order=50)  # fmt: skip

    add_sidebar_item(main_settings, "billing", {
        "title": _("Invoices"),
        "icon": "receipt_long",
        "link": reverse_lazy("admin:showcase_invoice_changelist"),
        "permission": allowed("showcase.view_invoice"),
        "count": "superapp.apps.showcase.sidebar.overdue_invoices",
    }, order=10)  # fmt: skip
    add_sidebar_item(main_settings, "billing", {
        "title": _("Subscriptions"),
        "icon": "update",
        "link": reverse_lazy("admin:showcase_subscription_changelist"),
        "permission": allowed("showcase.view_subscription"),
    }, order=20)  # fmt: skip

    add_sidebar_item(main_settings, "reporting", {
        "title": _("Reports"),
        "icon": "bar_chart",
        "link": reverse_lazy("admin:showcase_reports"),
        "permission": allowed("showcase.view_payment"),
    }, order=10)  # fmt: skip
