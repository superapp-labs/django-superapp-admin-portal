"""Models with a FileField for test_import_files, and their admins: the component has none of its own. They have no
migration: the tests create their tables, and connect django-cleanup to them as its ready() does for a project's."""

from django.db import models
from import_export import resources

from ..admin import SuperAppModelAdmin


class Receipt(models.Model):
    """A record whose stored file the importer must not reach."""

    title = models.CharField(max_length=50)
    scan = models.FileField(upload_to="receipts/")


class Expense(models.Model):
    """What the importer imports: a row with a file of its own."""

    subject = models.CharField(max_length=50)
    attachment = models.FileField(upload_to="expenses/", blank=True)


class ExpenseResource(resources.ModelResource):
    """A project's own resource that names the file column."""

    class Meta:
        model = Expense
        fields = ("id", "subject", "attachment")


class ExpenseAdmin(SuperAppModelAdmin):
    """django-import-export's default resource: every field of the model."""


class ExpenseWithResourceAdmin(SuperAppModelAdmin):
    resource_classes = [ExpenseResource]
