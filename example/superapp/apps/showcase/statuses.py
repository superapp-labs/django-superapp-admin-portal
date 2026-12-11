"""Status colours of the showcase's records: unfold's label types for @display(label=...), and the theme's pill tones
they map to (success → ok, danger → bad, warning → warn, info → info, primary → brand, anything else neutral)."""

from __future__ import annotations

from .models import InvoiceStatus, PaymentStatus, PayoutStatus, SubscriptionStatus

# unfold's label types (@display(label=...)), drawn as the theme's badges: success ok, danger bad, warning warn,
# info info, primary brand, anything else neutral.
PAYMENT_LABELS = {
    PaymentStatus.SUCCEEDED: "success",
    PaymentStatus.PENDING: "info",
    PaymentStatus.FAILED: "danger",
    PaymentStatus.REFUNDED: "",
    PaymentStatus.DISPUTED: "warning",
    PaymentStatus.UNCAPTURED: "warning",
    PaymentStatus.CANCELED: "",
}
INVOICE_LABELS = {
    InvoiceStatus.DRAFT: "",
    InvoiceStatus.OPEN: "info",
    InvoiceStatus.PAID: "success",
    InvoiceStatus.VOID: "",
    InvoiceStatus.UNCOLLECTIBLE: "danger",
}
SUBSCRIPTION_LABELS = {
    SubscriptionStatus.ACTIVE: "success",
    SubscriptionStatus.TRIALING: "primary",
    SubscriptionStatus.PAST_DUE: "danger",
    SubscriptionStatus.CANCELED: "",
}
PAYOUT_LABELS = {
    PayoutStatus.PAID: "success",
    PayoutStatus.PENDING: "info",
    PayoutStatus.IN_TRANSIT: "info",
    PayoutStatus.FAILED: "danger",
}
ACTIVE_LABELS = {True: "success", False: ""}

TONES = {"success": "ok", "danger": "bad", "warning": "warn", "info": "info", "primary": "brand"}
LABELS = {
    "payment": PAYMENT_LABELS,
    "invoice": INVOICE_LABELS,
    "subscription": SUBSCRIPTION_LABELS,
    "payout": PAYOUT_LABELS,
}


def tone_of(kind: str, status: object) -> str:
    """The pill tone of a ``kind`` ("payment", ...) record in ``status``."""
    return TONES.get(LABELS.get(kind, {}).get(status, ""), "neutral")
