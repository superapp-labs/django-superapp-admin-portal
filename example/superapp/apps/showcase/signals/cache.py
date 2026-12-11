"""Every save or delete of the showcase's records moves the cache version, so the overview never shows stale numbers
for longer than it takes to load a fragment (services/cache.py)."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models.signals import post_delete, post_save

from ..models import Customer, Invoice, InvoiceLine, Payment, Payout, Price, Product, Subscription
from ..services.cache import bump_version

WATCHED = (Customer, Invoice, InvoiceLine, Payment, Payout, Price, Product, Subscription)


def data_changed(sender: type, **kwargs: Any) -> None:
    transaction.on_commit(bump_version)


for model in WATCHED:
    post_save.connect(data_changed, sender=model, dispatch_uid=f"showcase-cache-save-{model.__name__}")
    post_delete.connect(data_changed, sender=model, dispatch_uid=f"showcase-cache-delete-{model.__name__}")
