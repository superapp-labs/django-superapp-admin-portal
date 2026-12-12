from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.validators import validate_email
from django.test import TestCase, override_settings
from django.utils import timezone

from ..models import Currency, Customer, Payment, PaymentStatus, Subscription
from ..services.seed import RECENT_REFUNDS


@override_settings(DEFAULT_LOGIN_EMAIL="demo@example.com", DEFAULT_LOGIN_PASSWORD="demo-pass")
class SeedCommandTests(TestCase):
    def seed(self, *args: str) -> str:
        out = StringIO()
        call_command("seed_showcase", "--days", "3", "--customers", "5", *args, stdout=out)
        return out.getvalue()

    def test_loads_small_data_and_the_demo_account(self):
        said = self.seed()
        self.assertIn("Loaded", said)
        self.assertEqual(Customer.objects.count(), 5)
        self.assertTrue(Payment.objects.exists())
        demo = get_user_model().objects.get_by_natural_key("demo@example.com")
        self.assertTrue(demo.is_superuser and demo.check_password("demo-pass"))

    def test_every_customers_email_passes_the_models_validation(self):
        """The model's EmailValidator takes ASCII addresses only ("chloe.jansen", not "chloé.jansen"): the admin's form
        and an import of the showcase's own export check it."""
        call_command("seed_showcase", "--days", "14", "--customers", "120", stdout=StringIO())
        for email in Customer.objects.values_list("email", flat=True):
            validate_email(email)

    def test_runs_once_unless_reset_and_reset_gives_the_same_data(self):
        self.seed()
        first = (Customer.objects.count(), Payment.objects.count(), Subscription.objects.count())
        emails = sorted(Customer.objects.values_list("email", flat=True))
        self.assertIn("loaded already", self.seed())
        self.seed("--reset")
        self.assertEqual((Customer.objects.count(), Payment.objects.count(), Subscription.objects.count()), first)
        self.assertEqual(sorted(Customer.objects.values_list("email", flat=True)), emails)

    def test_the_last_week_has_refunds_and_the_same_seed_the_same_ones(self):
        out = StringIO()
        call_command("seed_showcase", "--days", "14", "--customers", "40", stdout=out)
        week = timezone.now() - timedelta(days=7)

        def refunded() -> list[str]:
            found = Payment.objects.filter(status=PaymentStatus.REFUNDED, currency=Currency.EUR, created__gte=week)
            return sorted(found.values_list("public_id", flat=True))

        first = refunded()
        self.assertGreaterEqual(len(first), RECENT_REFUNDS)
        self.assertTrue(all(p.amount_refunded == p.amount for p in Payment.objects.filter(public_id__in=first)))
        call_command("seed_showcase", "--days", "14", "--customers", "40", "--reset", stdout=out)
        self.assertEqual(refunded(), first)
