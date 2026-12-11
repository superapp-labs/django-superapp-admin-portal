"""The showcase's admins, one per model (Django's admin autodiscovery imports this package)."""

from .customer import CustomerAdmin
from .invoice import InvoiceAdmin
from .payment import PaymentAdmin
from .payout import PayoutAdmin
from .price import PriceAdmin
from .product import ProductAdmin
from .subscription import SubscriptionAdmin

__all__ = [
    "CustomerAdmin",
    "InvoiceAdmin",
    "PaymentAdmin",
    "PayoutAdmin",
    "PriceAdmin",
    "ProductAdmin",
    "SubscriptionAdmin",
]
