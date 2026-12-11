"""The overview's right rail: recommendations a person can dismiss (kept in their session) and the setup guide's
steps, read from the payment settings (no query: the settings group is kept per process)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from ..models import PaymentSettings
from ..models.payment_settings import DEFAULT_DESCRIPTOR

DISMISSED_KEY = "showcase_dismissed_recommendations"


@dataclass(frozen=True)
class Recommendation:
    key: str
    title: Any
    text: Any
    link_label: Any
    url_name: str
    url_query: str = ""

    @property
    def href(self) -> str:
        return reverse(self.url_name) + self.url_query


RECOMMENDATIONS = (
    Recommendation(
        "failed_payments",
        _("Recover failed payments"),
        _("Retry declined cards automatically and email customers a link to update them."),
        _("Review failed payments"),
        "admin:showcase_payment_changelist",
        "?view=failed",
    ),
    Recommendation(
        "uncaptured",
        _("Capture authorised payments"),
        _("Uncaptured payments expire after 7 days and the money goes back to the customer."),
        _("View uncaptured payments"),
        "admin:showcase_payment_changelist",
        "?view=uncaptured",
    ),
    Recommendation(
        "past_due",
        _("Follow up on past due invoices"),
        _("Send a reminder before an invoice becomes uncollectible."),
        _("View past due invoices"),
        "admin:showcase_invoice_changelist",
        "?view=past_due",
    ),
)
RECOMMENDATION_KEYS = tuple(r.key for r in RECOMMENDATIONS)


def dismissed(session: Any) -> set[str]:
    return set(session.get(DISMISSED_KEY, []))


def recommendations_for(session: Any) -> list[Recommendation]:
    hidden = dismissed(session)
    return [r for r in RECOMMENDATIONS if r.key not in hidden]


def dismiss(session: Any, key: str) -> None:
    session[DISMISSED_KEY] = sorted(dismissed(session) | {key})


@dataclass(frozen=True)
class Step:
    title: Any
    done: bool
    href: str


def setup_steps() -> list[Step]:
    """What is left to set up payments, done ones first."""
    settings = PaymentSettings.load()
    payments_url = reverse("admin:settings") + "?open=" + PaymentSettings.key()
    steps = [
        Step(_("Add your first product"), True, reverse("admin:showcase_product_changelist")),
        Step(_("Set your statement descriptor"), settings.statement_descriptor != DEFAULT_DESCRIPTOR, payments_url),
        Step(_("Add a webhook signing secret"), bool(settings.webhook_signing_secret), payments_url),
        Step(_("Turn on email receipts"), settings.send_receipts, payments_url),
    ]
    return sorted(steps, key=lambda step: not step.done)
