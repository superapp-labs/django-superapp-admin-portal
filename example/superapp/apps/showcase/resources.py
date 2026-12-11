"""What "Export" writes for the lists that export (django-import-export, README.md "Import and export")."""

from django.utils.translation import gettext_lazy as _
from import_export import fields, resources

from .models import Customer, Payment


class PaymentResource(resources.ModelResource):
    customer_email = fields.Field(attribute="customer__email", column_name=_("Customer email"), readonly=True)

    class Meta:
        model = Payment
        fields = (
            "public_id", "amount", "currency", "status", "method", "card_brand", "last4", "fee", "amount_refunded",
            "description", "customer_email", "created",
        )  # fmt: skip
        export_order = fields
        import_id_fields = ("public_id",)

    def get_queryset(self):
        return super().get_queryset().select_related("customer")


class CustomerResource(resources.ModelResource):
    class Meta:
        model = Customer
        fields = ("public_id", "name", "email", "country", "phone", "balance", "currency", "created")
        export_order = fields
        import_id_fields = ("public_id",)
