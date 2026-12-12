"""Sample data for the showcase (``manage.py seed_showcase``): a small European SaaS business with a few hundred
customers, a growing stream of payments with weekly and daily rhythms, subscriptions, invoices and payouts.

Everything comes from one seeded ``random.Random``: the same seed and day give the same data. Times are relative to
now, so the overview always has today's payments."""

from __future__ import annotations

import bisect
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from ..models import (
    CardBrand,
    Collection,
    CollectionItem,
    Country,
    CreditNote,
    CreditNoteLine,
    Currency,
    Customer,
    FailureReason,
    Interval,
    Invoice,
    InvoiceLine,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Payout,
    PayoutStatus,
    Price,
    Product,
    Subscription,
    SubscriptionStatus,
    new_public_id,
)
from ..models.money import ZERO
from .payments import fee_for

BATCH = 1000
CENT = Decimal("0.01")

FIRST_NAMES = (
    "Anna", "Ben", "Clara", "David", "Elena", "Felix", "Greta", "Hugo", "Ines", "Jonas", "Klara", "Leon", "Mia",
    "Noah", "Olivia", "Paul", "Rosa", "Samuel", "Tara", "Victor", "Zoe", "Lukas", "Marta", "Emil", "Sofia", "Jan",
    "Amelie", "Oskar", "Hannah", "Theo", "Ioana", "Mateo", "Chloé", "Lars", "Aisha", "Kenji", "Priya", "Liam",
)  # fmt: skip
LAST_NAMES = (
    "Müller", "Schmidt", "Weber", "Fischer", "Wagner", "Becker", "Hoffmann", "Koch", "Richter", "Klein", "Wolf",
    "Martin", "Dubois", "Rossi", "García", "Jansen", "Nowak", "Popescu", "Larsen", "O'Brien", "Smith", "Brown",
    "Novak", "Lindqvist", "Moreau", "Ferrari", "Kowalski", "Ionescu", "Peeters", "Svensson",
)  # fmt: skip
COMPANIES = (
    "Northwind", "Bluebird Labs", "Kite & Co", "Fernweh Studio", "Lumen Analytics", "Pixelhaus", "Alpine Foods",
    "Brightside Health", "Copperleaf", "Driftwood Media", "Evergreen Legal", "Foxglove Design", "Harbor Logistics",
    "Ironbark Software", "Juniper Travel", "Kestrel Robotics", "Lighthouse Learning", "Maple Mobility",
)  # fmt: skip
DOMAINS = ("gmail.com", "outlook.com", "proton.me", "gmx.de", "web.de", "icloud.com", "yahoo.com")
COUNTRY_WEIGHTS = (
    (Country.DE, 30), (Country.FR, 10), (Country.NL, 8), (Country.AT, 6), (Country.GB, 8), (Country.US, 10),
    (Country.ES, 5), (Country.IT, 5), (Country.PL, 4), (Country.SE, 3), (Country.BE, 3), (Country.IE, 2),
    (Country.RO, 3), (Country.CA, 2), (Country.AU, 1),
)  # fmt: skip
TAGS = ("vip", "enterprise", "agency", "nonprofit", "partner", "trial")
SEGMENTS = ("smb", "mid-market", "enterprise")
METHOD_WEIGHTS = (
    (PaymentMethod.CARD, 64),
    (PaymentMethod.SEPA, 19),
    (PaymentMethod.PAYPAL, 12),
    (PaymentMethod.BANK_TRANSFER, 5),
)
BRAND_WEIGHTS = ((CardBrand.VISA, 55), (CardBrand.MASTERCARD, 35), (CardBrand.AMEX, 10))
CURRENCY_WEIGHTS = ((Currency.EUR, 90), (Currency.USD, 7), (Currency.GBP, 3))
# Payments per hour of the day, relative (a quiet night, a late-morning peak, an evening bump).
HOUR_WEIGHTS = (1, 1, 1, 1, 1, 2, 3, 5, 8, 10, 12, 12, 11, 10, 10, 9, 9, 9, 10, 11, 10, 7, 4, 2)
WEEKDAY_FACTOR = (1.0, 1.05, 1.08, 1.04, 1.0, 0.72, 0.62)  # Monday … Sunday
RECENT_REFUNDS = 4  # refunds in the last 7 days in the default currency, so the overview's breakdown shows some
ONE_OFF_DESCRIPTIONS = ("Order #{n}", "Onboarding workshop", "Extra storage", "Consulting hour", "Annual report export")
# (name, description, unit label, label colour, prices as (interval, amount))
CATALOGUE = (
    ("Starter", "For freelancers getting started.", "", "#314EF4",
     ((Interval.MONTH, "29.00"), (Interval.YEAR, "290.00"))),
    ("Growth", "For growing teams that need more seats and reports.", "", "#0055BC",
     ((Interval.MONTH, "99.00"), (Interval.YEAR, "990.00"))),
    ("Scale", "For companies with many teams and custom needs.", "", "#00A1C2", ((Interval.MONTH, "299.00"),)),
    ("Extra seat", "One more person on any plan.", "seat", "#ED6804", ((Interval.MONTH, "12.00"),)),
    ("Support plus", "Answers within 4 hours, every day.", "", "#3DA00B", ((Interval.MONTH, "49.00"),)),
    ("Onboarding package", "Two workshops to set up your account.", "", "#B3063D", ((Interval.ONE_TIME, "500.00"),)),
)  # fmt: skip
# Collections (an ordered list on a record page): their products by name, in order.
COLLECTIONS = (
    ("Featured on the pricing page", "The plans the pricing page shows, left to right.", ("Starter", "Growth", "Scale")),
    ("Add-ons", "What a plan can add, most asked for first.", ("Extra seat", "Support plus", "Onboarding package")),
)  # fmt: skip


@dataclass
class SeedResult:
    created: bool
    counts: dict[str, int] = field(default_factory=dict)


def _weighted(rng: random.Random, choices: Sequence[tuple[Any, int]]) -> Any:
    return rng.choices([value for value, _w in choices], weights=[w for _v, w in choices])[0]


def _money(value: float) -> Decimal:
    return Decimal(str(round(value, 2))).quantize(CENT)


def has_data() -> bool:
    return Customer.objects.exists()


@transaction.atomic
def reset() -> None:
    """Remove every showcase record (payments and invoices first: they protect their customers)."""
    CollectionItem.objects.all().delete()
    Collection.objects.all().delete()
    CreditNoteLine.objects.all().delete()
    CreditNote.objects.all().delete()
    InvoiceLine.objects.all().delete()
    Invoice.objects.all().delete()
    Payment.objects.all().delete()
    Subscription.objects.all().delete()
    Payout.objects.all().delete()
    Price.objects.all().delete()
    Product.objects.all().delete()
    Customer.objects.all().delete()


def demo_account() -> Any:
    """The demo account the sign-in form fills in (DEFAULT_LOGIN_EMAIL / DEFAULT_LOGIN_PASSWORD), made or updated: its
    sign-in name is the email, whether the user model's sign-in field is the username (Django's) or the email (the
    authentication app's)."""
    email = getattr(settings, "DEFAULT_LOGIN_EMAIL", "admin@example.com")
    user_model = get_user_model()
    user, _created = user_model.objects.get_or_create(**{user_model.USERNAME_FIELD: email}, defaults={"email": email})
    user.email = email
    user.first_name, user.last_name = "Demo", "Admin"
    user.is_staff = user.is_superuser = user.is_active = True
    user.set_password(getattr(settings, "DEFAULT_LOGIN_PASSWORD", "demo-admin-only"))
    user.save()
    return user


class Seeder:
    """Builds the records in memory, then writes them with bulk_create in batches."""

    def __init__(self, *, days: int, customers: int, seed: int = 42, now: datetime | None = None) -> None:
        self.rng = random.Random(seed)
        self.days = max(days, 1)
        self.customer_count = max(customers, 1)
        self.now = timezone.localtime(now or timezone.now())
        self.start = (self.now - timedelta(days=self.days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)

    def run(self) -> SeedResult:
        with transaction.atomic():
            prices = self.catalogue()
            self.collections()
            customers = self.customers()
            subscriptions = self.subscriptions(customers, prices)
            payments = self.payments(customers, subscriptions, prices)
            payouts = self.payouts(payments)
            Payment.objects.bulk_create(payments, batch_size=BATCH)
            invoices = self.invoices(subscriptions)
        return SeedResult(
            True,
            {
                "customers": len(customers),
                "subscriptions": len(subscriptions),
                "payments": len(payments),
                "payouts": len(payouts),
                "invoices": invoices,
            },
        )

    # ----------------------------------------------------------------------------------------------------- catalogue
    def catalogue(self) -> list[Price]:
        products, prices = [], []
        created = self.start - timedelta(days=200)
        for name, description, unit, color, offers in CATALOGUE:
            product = Product(
                public_id=new_public_id("prod", self.rng), name=name, description=description, unit_label=unit,
                label_color=color, created=created,
            )  # fmt: skip
            products.append(product)
            for interval, amount in offers:
                prices.append(
                    Price(
                        public_id=new_public_id("price", self.rng), product=product, amount=Decimal(amount),
                        interval=interval, created=created,
                    )
                )  # fmt: skip
        Product.objects.bulk_create(products)
        Price.objects.bulk_create(prices)  # bulk_create takes each product's new pk from the product itself
        return prices

    def collections(self) -> None:
        products = {product.name: product for product in Product.objects.all()}
        created = self.start - timedelta(days=100)
        for name, description, members in COLLECTIONS:
            collection = Collection.objects.create(name=name, description=description, created=created)
            CollectionItem.objects.bulk_create(
                CollectionItem(collection=collection, product=products[member], position=position)
                for position, member in enumerate(members, start=1)
                if member in products
            )

    # ----------------------------------------------------------------------------------------------------- customers
    def _created(self) -> datetime:
        """A customer's sign-up: a third before the window (the existing base), the rest growing towards now."""
        if self.rng.random() < 0.33:
            return self.start - timedelta(days=self.rng.uniform(1, 365))
        share = self.rng.random() ** 0.7  # more sign-ups lately
        moment = self.start + (self.now - self.start) * share
        return min(moment, self.now - timedelta(minutes=5))

    def customers(self) -> list[Customer]:
        made = []
        for n in range(self.customer_count):
            first, last = self.rng.choice(FIRST_NAMES), self.rng.choice(LAST_NAMES)
            business = self.rng.random() < 0.35
            name = self.rng.choice(COMPANIES) if business else f"{first} {last}"
            local = ".".join(slugify(part).replace("-", "") for part in (first, last))  # ASCII: "chloe.jansen"
            domain = f"{name.split()[0].lower().replace('&', '')}.com" if business else self.rng.choice(DOMAINS)
            balance = ZERO if self.rng.random() < 0.85 else _money(self.rng.choice((-1, 1)) * self.rng.uniform(5, 300))
            made.append(
                Customer(
                    public_id=new_public_id("cus", self.rng),
                    name=name,
                    email=f"{local}{n}@{domain}",
                    country=_weighted(self.rng, COUNTRY_WEIGHTS),
                    phone=f"+49 30 {self.rng.randint(1000000, 9999999)}" if self.rng.random() < 0.6 else "",
                    balance=balance,
                    tags=self.rng.sample(TAGS, k=self.rng.choice((0, 0, 1, 1, 2))),
                    metadata={"crm_id": f"hs_{self.rng.randint(10000, 99999)}", "segment": self.rng.choice(SEGMENTS)},
                    created=self._created(),
                )
            )
        made.sort(key=lambda customer: customer.created)
        Customer.objects.bulk_create(made, batch_size=BATCH)
        return made

    # ------------------------------------------------------------------------------------------------- subscriptions
    def subscriptions(self, customers: list[Customer], prices: list[Price]) -> list[Subscription]:
        recurring = [p for p in prices if p.interval != Interval.ONE_TIME and p.product.name != "Extra seat"]
        made = []
        for customer in customers:
            if self.rng.random() > 0.62:
                continue
            price = self.rng.choices(recurring, weights=[5, 2, 4, 1, 1, 2][: len(recurring)])[0]
            created = customer.created + timedelta(hours=self.rng.uniform(0, 72))
            created = min(created, self.now - timedelta(minutes=1))
            roll = self.rng.random()
            status, canceled = SubscriptionStatus.ACTIVE, None
            if (self.now - created).days < 14 and roll < 0.35:
                status = SubscriptionStatus.TRIALING
            elif roll < 0.15:
                status = SubscriptionStatus.CANCELED
                canceled = created + (self.now - created) * self.rng.uniform(0.2, 0.95)
            elif roll < 0.21:
                status = SubscriptionStatus.PAST_DUE
            period = timedelta(days=30 if price.interval == Interval.MONTH else 365)
            end = created + period
            while end < self.now:
                end += period
            made.append(
                Subscription(
                    public_id=new_public_id("sub", self.rng), customer=customer, price=price, status=status,
                    current_period_end=end, canceled_at=canceled, created=created,
                )
            )  # fmt: skip
        Subscription.objects.bulk_create(made, batch_size=BATCH)
        return made

    # ------------------------------------------------------------------------------------------------------ payments
    def _daily_count(self, day_index: int, day: datetime) -> int:
        """Payments of one day: a base that grows by half over the period, a weekly rhythm and some noise."""
        base = 48 * (self.customer_count / 400) ** 0.5
        trend = 1 + 0.5 * day_index / self.days
        noise = self.rng.gauss(1, 0.12)
        return max(int(base * trend * WEEKDAY_FACTOR[day.weekday()] * noise), 1)

    def _moment(self, day: datetime) -> datetime:
        hour = self.rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
        return day + timedelta(hours=hour, minutes=self.rng.randint(0, 59), seconds=self.rng.randint(0, 59))

    def _status(self, moment: datetime, method: str) -> str:
        age = self.now - moment
        roll = self.rng.random()
        if age < timedelta(days=2) and method in (PaymentMethod.SEPA, PaymentMethod.BANK_TRANSFER) and roll < 0.5:
            return PaymentStatus.PENDING
        if age < timedelta(days=7) and roll < 0.02:
            return PaymentStatus.UNCAPTURED
        if roll < 0.065:
            return PaymentStatus.FAILED
        if roll < 0.095:
            return PaymentStatus.REFUNDED
        if roll < 0.102:
            return PaymentStatus.DISPUTED
        return PaymentStatus.SUCCEEDED

    def _one_off_amount(self) -> Decimal:
        return _money(min(max(self.rng.lognormvariate(4.2, 0.8), 5), 2500))

    def payments(
        self, customers: list[Customer], subscriptions: list[Subscription], prices: list[Price]
    ) -> list[Payment]:
        signups = [customer.created for customer in customers]
        plans = {sub.customer_id: sub for sub in subscriptions}
        made = []
        for day_index in range(self.days):
            day = self.start + timedelta(days=day_index)
            for _ in range(self._daily_count(day_index, day)):
                moment = self._moment(day)
                if moment > self.now:
                    continue
                known = bisect.bisect_right(signups, moment)
                if not known:
                    continue
                customer = customers[self.rng.randrange(known)]
                made.append(self._payment(customer, plans.get(customer.pk), moment))
        made.sort(key=lambda payment: payment.created)
        self._recent_refunds(made)
        return made

    def _recent_refunds(self, made: list[Payment]) -> None:
        """At least RECENT_REFUNDS refunded payments in the last 7 days in the default currency (the overview's
        "Payments" breakdown): succeeded ones from before today, picked with the seed's random, so the same seed
        gives the same data."""
        since, before = self.now - timedelta(days=7), self.now - timedelta(days=1)
        recent = [p for p in made if p.created >= since and p.currency == Currency.EUR]
        missing = RECENT_REFUNDS - sum(p.status == PaymentStatus.REFUNDED for p in recent)
        candidates = [p for p in recent if p.status == PaymentStatus.SUCCEEDED and p.created <= before]
        for payment in self.rng.sample(candidates, min(max(missing, 0), len(candidates))):
            payment.status = PaymentStatus.REFUNDED
            payment.amount_refunded = payment.amount

    def _payment(self, customer: Customer, plan: Subscription | None, moment: datetime) -> Payment:
        method = _weighted(self.rng, METHOD_WEIGHTS)
        if plan is not None and self.rng.random() < 0.55:
            amount, currency = plan.price.amount, plan.price.currency
            description = f"{plan.price.product.name} plan"
        else:
            amount, currency = self._one_off_amount(), _weighted(self.rng, CURRENCY_WEIGHTS)
            description = self.rng.choice(ONE_OFF_DESCRIPTIONS).format(n=self.rng.randint(1000, 9999))
        status = self._status(moment, method)
        card = method == PaymentMethod.CARD
        return Payment(
            public_id=new_public_id("pi", self.rng),
            customer=customer,
            amount=amount,
            currency=currency,
            fee=fee_for(amount, method) if status not in (PaymentStatus.FAILED, PaymentStatus.PENDING) else ZERO,
            amount_refunded=amount if status == PaymentStatus.REFUNDED else ZERO,
            status=status,
            method=method,
            card_brand=_weighted(self.rng, BRAND_WEIGHTS) if card else "",
            last4=f"{self.rng.randint(0, 9999):04d}" if card else "",
            description=description,
            failure_reason=_weighted(self.rng, [(r, 1) for r in FailureReason])
            if status == PaymentStatus.FAILED
            else "",
            created=moment,
        )

    # ------------------------------------------------------------------------------------------------------- payouts
    def payouts(self, payments: list[Payment]) -> list[Payout]:
        """Every second day the settled euro balance goes to the bank: what settled two days earlier, in transit for
        a day, paid after that; the last one is pending."""
        currency = Currency.EUR
        settled = [
            p
            for p in payments
            if p.currency == currency
            and p.status in (PaymentStatus.SUCCEEDED, PaymentStatus.REFUNDED, PaymentStatus.DISPUTED)
        ]
        made: list[tuple[Payout, list[Payment]]] = []
        cut = self.start + timedelta(days=4)
        index = 0
        while cut <= self.now:
            carried = []
            while index < len(settled) and settled[index].created < cut - timedelta(days=2):
                carried.append(settled[index])
                index += 1
            amount = sum((p.net for p in carried), ZERO)
            if carried and amount > 0:
                arrival = (cut + timedelta(days=1)).date()
                status = PayoutStatus.PAID if arrival < self.now.date() else PayoutStatus.IN_TRANSIT
                payout = Payout(
                    public_id=new_public_id("po", self.rng), amount=amount, currency=currency, status=status,
                    arrival_date=arrival, created=cut,
                )  # fmt: skip
                made.append((payout, carried))
            cut += timedelta(days=2)
        if made:
            made[-1][0].status = PayoutStatus.PENDING
            if len(made) > 6:
                made[-7][0].status = PayoutStatus.FAILED  # one failed payout to look at
        Payout.objects.bulk_create([payout for payout, _carried in made])
        for payout, carried in made:
            for payment in carried:
                payment.payout = payout
        return [payout for payout, _carried in made]

    # ------------------------------------------------------------------------------------------------------ invoices
    def invoices(self, subscriptions: Iterable[Subscription]) -> int:
        """A monthly invoice per subscription over the period, with its lines; recent ones open or draft."""
        rows: list[tuple[Invoice, list[InvoiceLine]]] = []
        for sub in subscriptions:
            if sub.status == SubscriptionStatus.TRIALING:
                continue
            moment = max(sub.created, self.start)
            end = sub.canceled_at or self.now
            step = timedelta(days=30 if sub.price.interval == Interval.MONTH else 365)
            while moment < end:
                rows.append(self._invoice(sub, moment))
                moment += step
        rows.sort(key=lambda row: row[0].created)
        invoices = []
        number = 0
        for invoice, _lines in rows:
            if invoice.status != InvoiceStatus.DRAFT:  # a draft gets its number when it is finalised
                number += 1
                invoice.number = f"ACME-{number:04d}"
                invoice.finalized_at = invoice.created
            if invoice.status == InvoiceStatus.PAID:
                invoice.amount_paid = invoice.total
            invoices.append(invoice)
        Invoice.objects.bulk_create(invoices, batch_size=BATCH)
        lines = []
        for invoice, invoice_lines in rows:
            for line in invoice_lines:
                line.invoice = invoice
                lines.append(line)
        InvoiceLine.objects.bulk_create(lines, batch_size=BATCH)
        return len(invoices)

    def _invoice(self, sub: Subscription, moment: datetime) -> tuple[Invoice, list[InvoiceLine]]:
        lines = [InvoiceLine(description=f"{sub.price.product.name} plan", quantity=1, unit_amount=sub.price.amount)]
        if self.rng.random() < 0.3:
            lines.append(
                InvoiceLine(description="Extra seat", quantity=self.rng.randint(1, 5), unit_amount=Decimal("12.00"))
            )
        total = sum((line.amount for line in lines), ZERO)
        due = (moment + timedelta(days=14)).date()
        age = (self.now - moment).days
        roll = self.rng.random()
        if age < 3 and roll < 0.3:
            status = InvoiceStatus.DRAFT
        elif age < 20 or (sub.status == SubscriptionStatus.PAST_DUE and age < 45):
            status = InvoiceStatus.OPEN if roll < 0.7 else InvoiceStatus.PAID
        elif roll < 0.02:
            status = InvoiceStatus.UNCOLLECTIBLE
        elif roll < 0.05:
            status = InvoiceStatus.VOID
        else:
            status = InvoiceStatus.PAID
        invoice = Invoice(
            public_id=new_public_id("in", self.rng), customer=sub.customer, status=status, total=total,
            currency=sub.price.currency, due_date=due, created=moment,
        )  # fmt: skip
        return invoice, lines
