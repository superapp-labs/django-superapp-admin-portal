"""Import and export on every admin, held to what each person may do there (ui/exchange_access.py), with
django-import-export's resource of every field or a resource the admin names. Each imported row is validated by the
model (`validating`), unless the resource's Meta says otherwise."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from import_export import resources

from ..ui.data_exchange import validating
from .file_models import Expense, ExpenseResource, FileModelsTestCase, staff

URLS = "superapp.apps.admin_portal.tests.urls"
SITE = "expense_exchange_test"  # ExpenseAdmin: no resource of its own, status read-only, approval excluded


def _superuser(name="boss"):
    user_model = get_user_model()
    value = f"{name}@example.com" if "email" in user_model.USERNAME_FIELD else name
    return user_model.objects.create(**{user_model.USERNAME_FIELD: value, "is_staff": True, "is_superuser": True})


def _url(name, site=SITE, model="admin_portal_expense"):
    return reverse(f"{site}:{model}_{name}")


def _preview(client, text, site=SITE, model="admin_portal_expense"):
    upload = SimpleUploadedFile("rows.csv", text.encode())
    return client.post(_url("import", site, model), {"format": "0", "resource": "0", "import_file": upload})


def _confirm(client, preview, site=SITE, model="admin_portal_expense"):
    confirm = preview.context["confirm_form"]
    return client.post(_url("process_import", site, model), {name: confirm[name].value() for name in confirm.fields})


def _problems(preview):
    """Each refused row's number and its problems, as the preview lists them."""
    return {row.number: row.error_dict for row in preview.context["result"].invalid_rows}


def _export(client, boxes, site=SITE, model="admin_portal_expense"):
    response = client.post(_url("export", site, model), {"format": "0", "resource": "0", **dict.fromkeys(boxes, "on")})
    return b"".join(response.streaming_content).decode("utf-8-sig").splitlines()


@override_settings(ROOT_URLCONF=URLS)
class ExportTests(FileModelsTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(_superuser())
        Expense.objects.create(subject="Taxi", approved=True)

    def test_every_admin_offers_both(self):
        page = self.client.get(_url("changelist")).content.decode()
        self.assertIn(_url("import"), page)
        self.assertIn(_url("export"), page)

    def test_only_the_fields_the_person_sees(self):
        boxes = [f"expenseresource_{name}" for name in ("id", "subject", "status", "approved")]
        rows = _export(self.client, boxes)
        self.assertEqual(rows[0], "id,subject,status")  # the approval is left out of the admin's form


@override_settings(ROOT_URLCONF=URLS)
class SecretExportTests(TestCase):
    def test_a_secret_never_appears_in_an_export(self):
        """SecretUserAdmin: email and first name are secrets, and the page shows no password."""
        get_user_model().objects.create(username="ava", email="ava-key@example.com", first_name="Keyholder")
        self.client.force_login(_superuser())
        dialog = self.client.get(_url("export", "secret_test", "auth_user")).content.decode()
        self.assertNotIn("userresource_email", dialog)
        boxes = [f"userresource_{name}" for name in ("id", "username", "email", "first_name", "password")]
        rows = _export(self.client, boxes, "secret_test", "auth_user")
        self.assertEqual(rows[0], "id,username")
        self.assertNotIn("ava-key@example.com", "\n".join(rows))
        self.assertNotIn("Keyholder", "\n".join(rows))


@override_settings(ROOT_URLCONF=URLS)
class ImportTests(FileModelsTestCase):
    def setUp(self):
        super().setUp()
        self.expense = Expense.objects.create(subject="Trip")

    def test_an_excluded_column_is_ignored_and_named(self):
        self.client.force_login(_superuser())
        preview = _preview(self.client, "subject,approved\nTaxi,1\n")
        self.assertEqual(preview.context["ui_ignored_columns"], ["approved"])
        self.assertContains(preview, "Not imported")
        _confirm(self.client, preview)
        self.assertFalse(Expense.objects.get(subject="Taxi").approved)

    def test_a_read_only_field_is_refused_unless_unchanged(self):
        self.client.force_login(_superuser())
        changed = _preview(self.client, f"id,subject,status\n{self.expense.pk},Trip,paid\n")
        self.assertIn("status", _problems(changed)[1])
        unchanged = _preview(self.client, f"id,subject,status\n{self.expense.pk},Train,draft\n")
        self.assertEqual(_problems(unchanged), {})
        _confirm(self.client, unchanged)
        self.expense.refresh_from_db()
        self.assertEqual((self.expense.subject, self.expense.status), ("Train", "draft"))

    def test_someone_who_may_only_add_cannot_change_a_row(self):
        self.client.force_login(staff("adder", "add_expense", "view_expense"))
        preview = _preview(self.client, f"id,subject\n{self.expense.pk},Renamed\n,Hotel\n")
        self.assertEqual(_problems(preview)[1], {"__all__": ["You may not change this expense."]})
        _confirm(self.client, preview)
        self.assertEqual(set(Expense.objects.values_list("subject", flat=True)), {"Trip", "Hotel"})

    def test_a_delete_needs_the_delete_permission(self):
        row = f"id,subject,delete\n{self.expense.pk},Trip,1\n"
        self.client.force_login(staff("editor", "add_expense", "change_expense", "view_expense"))
        refused = _preview(self.client, row, "deleting_expense_test")
        self.assertEqual(_problems(refused)[1], {"__all__": ["You may not delete this expense."]})
        self.client.force_login(staff("remover", "change_expense", "view_expense", "delete_expense"))
        _confirm(self.client, _preview(self.client, row, "deleting_expense_test"), "deleting_expense_test")
        self.assertFalse(Expense.objects.filter(pk=self.expense.pk).exists())

    def test_a_row_the_model_refuses_is_not_imported(self):
        """ExpenseResource doesn't ask for clean_model_instances; Expense.subject holds 50 characters, which SQLite
        doesn't check."""
        self.client.force_login(_superuser())
        too_long = "x" * 51
        preview = _preview(self.client, f"id,subject\n,{too_long}\n", "import_files_resource_test")
        self.assertContains(preview, "at most 50 characters")
        self.assertIsNone(preview.context.get("confirm_form"))  # nothing left to import
        self.assertFalse(Expense.objects.filter(subject=too_long).exists())


@override_settings(ROOT_URLCONF=URLS)
class ScopedTests(TestCase):
    """ScopedExchangeGroupAdmin: each person has only the groups named after them."""

    def setUp(self):
        self.client.force_login(_superuser("ava"))
        self.mine = Group.objects.create(name="ava editors")
        self.theirs = Group.objects.create(name="ben editors")

    def test_an_import_cant_reach_another_persons_row(self):
        rows = f"id,name\n{self.theirs.pk},ava took it\n"
        preview = _preview(self.client, rows, "scoped_exchange_test", "auth_group")
        self.assertIn("Leave it empty to add one.", str(_problems(preview)[1]["id"]))
        self.theirs.refresh_from_db()
        self.assertEqual(self.theirs.name, "ben editors")

    def test_an_export_has_only_their_rows(self):
        boxes = ["exchangegroupresource_id", "exchangegroupresource_name"]
        rows = _export(self.client, boxes, "scoped_exchange_test", "auth_group")
        self.assertEqual(rows[1:], [f"{self.mine.pk},ava editors"])


class ValidatingTests(SimpleTestCase):
    def test_a_resource_keeps_its_own_choice(self):
        class Unchecked(resources.ModelResource):
            class Meta:
                model = Expense
                clean_model_instances = False

        self.assertTrue(validating(ExpenseResource)._meta.clean_model_instances)
        self.assertEqual(validating(ExpenseResource)._meta.fields, ExpenseResource._meta.fields)
        self.assertFalse(validating(Unchecked)._meta.clean_model_instances)
