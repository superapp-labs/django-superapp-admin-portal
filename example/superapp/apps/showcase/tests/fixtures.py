"""Small records for the showcase's tests: a customer, payments at given times, a subscription."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone

from ..models import (
    Customer,
    Interval,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Price,
    Product,
    Subscription,
    SubscriptionStatus,
)


def superuser(username: str = "boss@example.com") -> Any:
    return get_user_model().objects.create_superuser(username=username, email=username, password="x")


def staff(username: str = "staff@example.com", *permissions: str) -> Any:
    from django.contrib.auth.models import Permission

    user = get_user_model().objects.create_user(username=username, email=username, password="x", is_staff=True)
    for name in permissions:
        app_label, codename = name.split(".")
        user.user_permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))
    return user


def customer(name: str = "Jane Diaz", created: datetime | None = None, **fields: Any) -> Customer:
    return Customer.objects.create(
        name=name, email=fields.pop("email", f"{name.split()[0].lower()}@example.com"),
        created=created or timezone.now() - timedelta(days=30), **fields,
    )  # fmt: skip


def payment(owner: Customer, amount: str, created: datetime, **fields: Any) -> Payment:
    fields.setdefault("status", PaymentStatus.SUCCEEDED)
    fields.setdefault("method", PaymentMethod.CARD)
    fields.setdefault("fee", Decimal("0.00"))
    return Payment.objects.create(customer=owner, amount=Decimal(amount), created=created, **fields)


def price(amount: str = "29.00", interval: str = Interval.MONTH, name: str = "Starter") -> Price:
    product = Product.objects.create(name=name)
    return Price.objects.create(product=product, amount=Decimal(amount), interval=interval)


def subscription(owner: Customer, plan: Price, created: datetime, **fields: Any) -> Subscription:
    fields.setdefault("status", SubscriptionStatus.ACTIVE)
    return Subscription.objects.create(
        customer=owner, price=plan, created=created, current_period_end=created + timedelta(days=30), **fields
    )


class FreshCache:
    """Mixin: every test starts with an empty cache (the overview's numbers and their version)."""

    def setUp(self) -> None:
        super().setUp()  # type: ignore[misc]
        cache.clear()
