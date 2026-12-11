from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class ShowcaseConfig(AppConfig):
    """A Stripe-like sample business (payments, customers, billing) that shows every part of the admin theme."""

    name = "superapp.apps.showcase"
    label = "showcase"
    verbose_name = _("Showcase")
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from superapp.apps.admin_portal.audit import register_action_labels

        from . import signals  # noqa: F401  (cache invalidation on every save)
        from . import widgets

        widgets.register()  # the overview's dashboard widgets

        register_action_labels(
            {
                "showcase.payment_refunded": _("Payment refunded"),
                "showcase.payment_captured": _("Payment captured"),
                "showcase.payment_canceled": _("Payment canceled"),
                "showcase.invoice_sent": _("Invoice sent"),
                "showcase.invoice_voided": _("Invoice voided"),
                "showcase.invoice_finalized": _("Invoice finalised"),
                "showcase.invoice_payment_applied": _("Payment applied to invoice"),
                "showcase.invoice_paid": _("Invoice paid"),
                "showcase.invoice_uncollectible": _("Invoice marked uncollectible"),
                "showcase.invoice_duplicated": _("Invoice duplicated"),
                "showcase.credit_note_issued": _("Credit note issued"),
                "showcase.credit_note_sent": _("Credit note sent"),
                "showcase.seeded": _("Sample data loaded"),
            }
        )
