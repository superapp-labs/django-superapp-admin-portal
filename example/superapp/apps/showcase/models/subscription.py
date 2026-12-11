"""A subscription: a customer paying a recurring price."""

from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .public_id import PublicIdModel


class SubscriptionStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    TRIALING = "trialing", _("Trialing")
    PAST_DUE = "past_due", _("Past due")
    CANCELED = "canceled", _("Canceled")


# Subscriptions that count towards monthly recurring revenue.
EARNING = (SubscriptionStatus.ACTIVE, SubscriptionStatus.PAST_DUE)


class SubscriptionQuerySet(models.QuerySet["Subscription"]):
    def earning(self) -> SubscriptionQuerySet:
        return self.filter(status__in=EARNING)


class Subscription(PublicIdModel):
    public_id_prefix: ClassVar[str] = "sub"

    customer = models.ForeignKey(
        "showcase.Customer", verbose_name=_("customer"), on_delete=models.PROTECT, related_name="subscriptions"
    )
    price = models.ForeignKey(
        "showcase.Price", verbose_name=_("price"), on_delete=models.PROTECT, related_name="subscriptions"
    )
    status = models.CharField(
        _("status"), max_length=10, choices=SubscriptionStatus.choices, default=SubscriptionStatus.ACTIVE
    )
    current_period_end = models.DateTimeField(_("current period ends"))
    canceled_at = models.DateTimeField(_("canceled"), null=True, blank=True)
    created = models.DateTimeField(_("created"), default=timezone.now)

    objects = SubscriptionQuerySet.as_manager()

    class Meta:
        verbose_name = _("subscription")
        verbose_name_plural = _("subscriptions")
        ordering = ["-created"]
        indexes = [
            models.Index(fields=["-created"], name="showcase_subscription_created"),
            models.Index(fields=["status", "-created"], name="showcase_subscription_status"),
        ]

    def __str__(self) -> str:
        return self.public_id
