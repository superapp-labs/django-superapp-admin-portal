"""Duplicate (ui/editor.py, duplicate_object) leaves files with the original: the copy and its copied line items start
without them, so clearing the copy's files never makes django-cleanup delete the original's."""

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import override_settings
from django.urls import reverse

from .file_models import Expense, ExpenseLine, FileModelsTestCase

URLS = "superapp.apps.admin_portal.tests.urls"


@override_settings(ROOT_URLCONF=URLS)
class DuplicateFilesTests(FileModelsTestCase):
    def setUp(self):
        super().setUp()
        user_model = get_user_model()
        name = "duplicator@example.com" if "email" in user_model.USERNAME_FIELD else "duplicator"
        self.client.force_login(
            user_model.objects.create(**{user_model.USERNAME_FIELD: name, "is_staff": True, "is_superuser": True})
        )
        self.original = Expense.objects.create(subject="Trip", attachment=ContentFile(b"trip", name="trip.txt"))
        self.line = ExpenseLine.objects.create(
            expense=self.original, title="Taxi", attachment=ContentFile(b"taxi", name="taxi.txt")
        )
        self.client.post(reverse("duplicate_files_test:admin_portal_expense_duplicate", args=[self.original.pk]))
        self.copy = Expense.objects.exclude(pk=self.original.pk).get()

    def test_the_copy_and_its_lines_start_without_files(self):
        self.assertEqual((self.copy.subject, self.copy.attachment.name), ("Trip", ""))
        self.assertEqual([(line.title, line.attachment.name) for line in self.copy.lines.all()], [("Taxi", "")])

    def test_clearing_the_copys_files_keeps_the_originals(self):
        copied_line = self.copy.lines.get()
        with self.captureOnCommitCallbacks(execute=True):  # django-cleanup deletes once the change commits
            self.copy.attachment = ""
            self.copy.save()
            copied_line.attachment = ""
            copied_line.save()
        self.assertTrue(default_storage.exists(self.original.attachment.name))
        self.assertTrue(default_storage.exists(self.line.attachment.name))
