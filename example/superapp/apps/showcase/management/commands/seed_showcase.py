"""manage.py seed_showcase [--days 120] [--customers 400] [--seed 42] [--reset]: the showcase's sample data and the
demo account (example/README.md); with the authentication app, the account's demo sign-in security too
(services/demo_security.py), and the secret and recovery codes its sign-in's second step takes."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandParser
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.audit import acting, record

from ...models import Payment, PaymentStatus
from ...services import demo_security, seed
from ...services.cache import bump_version
from ...services.notifications import tell_team
from ...services.payments import report_failure


class Command(BaseCommand):
    help = "Load the showcase's sample payments, customers, subscriptions, invoices and payouts."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--days", type=int, default=120, help="Days of payments, ending today (default 120).")
        parser.add_argument("--customers", type=int, default=400, help="Number of customers (default 400).")
        parser.add_argument(
            "--seed", type=int, default=42, help="Seed of the random data: the same seed, the same data."
        )
        parser.add_argument("--reset", action="store_true", help="Remove the showcase's records first.")

    def handle(self, *args: Any, days: int, customers: int, reset: bool, **options: Any) -> None:
        user = seed.demo_account()
        self.stdout.write(f"Demo account: {user.get_username()}")
        security = demo_security.seed_security(user)
        if security is not None:
            self.stdout.write(f"Its second step (demo only): authenticator app secret {security.totp_secret}")
            self.stdout.write(f"  or a recovery code: {', '.join(security.recovery_codes[:3])}")
        if reset:
            seed.reset()
        elif seed.has_data():
            self.stdout.write("Sample data is loaded already. Run with --reset to load it again.")
            return
        with acting(label="seed_showcase"):
            result = seed.Seeder(days=days, customers=customers, seed=options["seed"]).run()
            record("showcase.seeded", details={**result.counts, "days": days, "seed": options["seed"]})
        bump_version()
        self._notify(result.counts)
        summary = ", ".join(f"{count} {name}" for name, count in result.counts.items())
        self.stdout.write(self.style.SUCCESS(f"Loaded {summary}."))

    def _notify(self, counts: dict[str, int]) -> None:
        body = _("%(payments)s payments, %(customers)s customers and %(subscriptions)s subscriptions.") % {
            name: f"{count:,}" for name, count in counts.items()
        }
        if not tell_team(_("Sample data loaded"), body=body, level="success"):
            return
        failed = (
            Payment.objects.filter(status=PaymentStatus.FAILED).select_related("customer").order_by("-created").first()
        )
        if failed is not None:
            report_failure(failed)
