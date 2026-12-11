"""A customer's recent activity for their record page: three small queries, one per module."""

from __future__ import annotations

from dataclasses import dataclass

from ..models import Customer, Invoice, Payment, Subscription

SHOWN = 5


@dataclass(frozen=True)
class Activity:
    payments: list[Payment]
    subscriptions: list[Subscription]
    invoices: list[Invoice]


def related_activity(customer: Customer, shown: int = SHOWN) -> Activity:
    return Activity(
        payments=list(Payment.objects.filter(customer=customer).order_by("-created")[:shown]),
        subscriptions=list(
            Subscription.objects.filter(customer=customer).select_related("price__product").order_by("-created")[:shown]
        ),
        invoices=list(Invoice.objects.filter(customer=customer).order_by("-created")[:shown]),
    )
