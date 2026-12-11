"""An import never sets a FileField (ui/data_exchange.py, without_file_columns), with django-import-export's default
resource or a project's own: a cell that names another record's stored file leaves the row without a file, and
django-cleanup never deletes that file. An export imported back keeps each row's file; imports of models without files
work as before."""

import tempfile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, models
from django.test import TestCase, override_settings
from django.urls import reverse
from django_cleanup import cache, handlers

from .file_models import Expense, Receipt

URLS = "superapp.apps.admin_portal.tests.urls"
SITES = ("import_files_test", "import_files_resource_test")  # the default resource, then a project's own
HTMX = {"HX-Request": "true", "HX-Target": "modal-content"}


def _superuser(name):
    user_model = get_user_model()
    value = f"{name}@example.com" if "email" in user_model.USERNAME_FIELD else name
    return user_model.objects.create(**{user_model.USERNAME_FIELD: value, "is_staff": True, "is_superuser": True})


def _import(client, admin, data):
    """Preview, then confirm, a CSV import through the admin's own views (`admin`: "<site>:<app>_<model>")."""
    upload = SimpleUploadedFile("rows.csv", data.encode())
    preview = client.post(reverse(f"{admin}_import"), {"format": "0", "resource": "0", "import_file": upload})
    confirm = preview.context["confirm_form"]
    return client.post(reverse(f"{admin}_process_import"), {name: confirm[name].value() for name in confirm.fields})


def _clean_up_files_of(*test_models):
    """django-cleanup's handlers on these models, as its ready() connects them for a project's models."""
    for model in test_models:
        for field in model._meta.concrete_fields:
            if isinstance(field, models.FileField):
                cache.add_field_for_model(cache.get_model_name(model), field.name, field)
    handlers.connect()


@override_settings(ROOT_URLCONF=URLS)
class ImportFileColumnTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # Committed before the class's transaction, as migrate would: the admin log caches the content type's ID.
        with connection.schema_editor() as editor:
            editor.create_model(Receipt)
            editor.create_model(Expense)
        ContentType.objects.get_for_models(Receipt, Expense)
        _clean_up_files_of(Receipt, Expense)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        ContentType.objects.filter(app_label="admin_portal", model__in=("receipt", "expense")).delete()
        ContentType.objects.clear_cache()
        with connection.schema_editor() as editor:
            editor.delete_model(Expense)
            editor.delete_model(Receipt)

    def setUp(self):
        self.enterContext(override_settings(MEDIA_ROOT=self.enterContext(tempfile.TemporaryDirectory())))
        self.client.force_login(_superuser("importer"))
        self.receipt = Receipt.objects.create(title="Q3", scan=ContentFile(b"receipt", name="q3.txt"))

    def _import(self, site, row):
        return _import(self.client, f"{site}:admin_portal_expense", f"id,subject,attachment\n{row}\n")

    def test_a_cell_naming_another_records_file_leaves_the_row_without_one(self):
        for site in SITES:
            with self.subTest(site):
                self._import(site, f",{site},{self.receipt.scan.name}")
                self.assertEqual(Expense.objects.get(subject=site).attachment.name, "")

    def test_the_other_records_file_stays_after_a_second_import(self):
        for site in SITES:
            with self.subTest(site):
                self._import(site, f",{site},{self.receipt.scan.name}")
                expense = Expense.objects.get(subject=site)
                with self.captureOnCommitCallbacks(execute=True):  # django-cleanup deletes once the import commits
                    self._import(site, f"{expense.pk},{site},")
                self.assertTrue(default_storage.exists(self.receipt.scan.name))

    def test_an_export_imported_back_keeps_each_rows_file(self):
        fields = {f"expenseresource_{name}": "on" for name in ("id", "subject", "attachment")}
        for site in SITES:
            with self.subTest(site):
                expense = Expense.objects.create(subject=site, attachment=ContentFile(b"taxi", name="taxi.txt"))
                export = self.client.post(
                    reverse(f"{site}:admin_portal_expense_export"), {"format": "0", "resource": "0", **fields}
                )
                rows = b"".join(export.streaming_content).decode("utf-8-sig")
                self.assertIn(f"{expense.pk},{site},{expense.attachment.name}", rows)  # the export keeps the names
                with self.captureOnCommitCallbacks(execute=True):
                    _import(self.client, f"{site}:admin_portal_expense", rows)
                expense.refresh_from_db()
                self.assertTrue(expense.attachment.name.startswith("expenses/taxi"))
                self.assertTrue(default_storage.exists(expense.attachment.name))

    def test_the_column_list_and_template_leave_the_file_out(self):
        for site in SITES:
            with self.subTest(site):
                dialog = self.client.get(reverse(f"{site}:admin_portal_expense_import"), headers=HTMX).content.decode()
                self.assertIn('data-column="subject"', dialog)
                self.assertNotIn('data-column="attachment"', dialog)
                template = reverse(f"{site}:admin_portal_expense_import_template", args=["csv"])
                self.assertEqual(self.client.get(template).content.decode().splitlines()[0], "id,subject")


@override_settings(ROOT_URLCONF=URLS)
class ImportWithoutFilesTests(TestCase):
    def test_a_model_without_file_fields_imports_as_before(self):
        self.client.force_login(_superuser("groups"))
        _import(self.client, "exchange_test:auth_group", "id,name\n,Writers\n")
        self.assertTrue(Group.objects.filter(name="Writers").exists())
