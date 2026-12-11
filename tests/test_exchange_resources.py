"""An admin imports and exports only through a resource it names (ui/data_exchange.py). Without one it has no Import or
Export, and each of their URLs answers 403: django-import-export's fallback, a resource of every model field, would
write fields the admin keeps read-only and export fields its form leaves out."""

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse

from .file_models import Expense, FileModelsTestCase

EXCHANGE_URLS = (("import", ()), ("process_import", ()), ("import_template", ("csv",)), ("export", ()))


def _superuser():
    user_model = get_user_model()
    value = "boss@example.com" if "email" in user_model.USERNAME_FIELD else "boss"
    return user_model.objects.create(**{user_model.USERNAME_FIELD: value, "is_staff": True, "is_superuser": True})


def _url(site, name, args=()):
    return reverse(f"{site}:admin_portal_expense_{name}", args=args)


@override_settings(ROOT_URLCONF="superapp.apps.admin_portal.tests.urls")
class ResourceRequiredTests(FileModelsTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(_superuser())
        Expense.objects.create(subject="Taxi", attachment="expenses/withheld.txt")

    def test_an_admin_without_a_resource_offers_neither(self):
        page = self.client.get(_url("no_resource_test", "changelist")).content.decode()
        self.assertNotIn(_url("no_resource_test", "import"), page)
        self.assertNotIn(_url("no_resource_test", "export"), page)

    def test_each_import_and_export_url_answers_403(self):
        for name, args in EXCHANGE_URLS:
            for send in (self.client.get, self.client.post):
                with self.subTest(name, method=send.__name__):
                    self.assertEqual(send(_url("no_resource_test", name, args)).status_code, 403)

    def test_an_admin_that_names_one_offers_both(self):
        page = self.client.get(_url("import_files_resource_test", "changelist")).content.decode()
        self.assertIn(_url("import_files_resource_test", "import"), page)
        self.assertIn(_url("import_files_resource_test", "export"), page)
