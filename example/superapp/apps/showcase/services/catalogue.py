"""The product catalogue: products and their prices."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction

from ..models import Price, Product


@transaction.atomic
def create_product(
    *, name: str, description: str, label_color: str, active: bool, amount: Decimal, currency: str, interval: str
) -> Product:
    """A product with its first price, both saved or neither."""
    product = Product(name=name, description=description, label_color=label_color, active=active)
    product.full_clean()
    product.save()
    price = Price(product=product, amount=amount, currency=currency, interval=interval, active=active)
    price.full_clean()
    price.save()
    return product
