"""The showcase's admins, one per model (Django's admin autodiscovery imports this package)."""

from .collection import CollectionAdmin, CollectionItemAdmin
from .customer import CustomerAdmin
from .invoice import InvoiceAdmin
from .payment import PaymentAdmin
from .payout import PayoutAdmin
from .price import PriceAdmin
from .product import ProductAdmin
from .subscription import SubscriptionAdmin

__all__ = [
    "CollectionAdmin",
    "CollectionItemAdmin",
    "CustomerAdmin",
    "InvoiceAdmin",
    "PaymentAdmin",
    "PayoutAdmin",
    "PriceAdmin",
    "ProductAdmin",
    "SubscriptionAdmin",
]
