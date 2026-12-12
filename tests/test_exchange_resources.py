"""An admin imports and exports only through a resource it names (ui/data_exchange.py). Without one it has no Import or
Export, and each of their URLs answers 403: django-import-export's fallback, a resource of every model field, would
write fields the admin keeps read-only and export fields its form leaves out. Each imported row is validated by the
model (`validating`), unless the resource's Meta says otherwise."""

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from import_export import resources

from ..ui.data_exchange import validating
from .file_models import Expense, ExpenseResource, FileModelsTestCase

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


@override_settings(ROOT_URLCONF="superapp.apps.admin_portal.tests.urls")
class ImportValidationTests(FileModelsTestCase):
    def test_a_row_the_model_refuses_is_not_imported(self):
        """ExpenseResource doesn't ask for clean_model_instances; Expense.subject holds 50 characters, which SQLite
        doesn't check."""
        self.client.force_login(_superuser())
        too_long = "x" * 51
        upload = SimpleUploadedFile("rows.csv", f"id,subject\n,{too_long}\n".encode())
        data = {"format": "0", "resource": "0", "import_file": upload}
        preview = self.client.post(_url("import_files_resource_test", "import"), data)
        self.assertContains(preview, "at most 50 characters")
        self.assertIsNone(preview.context.get("confirm_form"))  # nothing left to import
        self.assertFalse(Expense.objects.filter(subject=too_long).exists())


class ValidatingTests(SimpleTestCase):
    def test_a_resource_keeps_its_own_choice(self):
        class Unchecked(resources.ModelResource):
            class Meta:
                model = Expense
                clean_model_instances = False

        self.assertTrue(validating(ExpenseResource)._meta.clean_model_instances)
        self.assertEqual(validating(ExpenseResource)._meta.fields, ExpenseResource._meta.fields)
        self.assertFalse(validating(Unchecked)._meta.clean_model_instances)
