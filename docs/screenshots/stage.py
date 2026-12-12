"""Activity for the audit-trail screenshots (take.mjs), on a copy of the example project's database only: what the
admin records for a failed sign-in, a sign-in, a few saves, a refund and an export, as their own code records them.

    cp example/db.sqlite3 /tmp/shots.sqlite3
    cd example && DATABASE_PATH=/tmp/shots.sqlite3 .venv/bin/python manage.py shell < ../docs/screenshots/stage.py
"""

import os

from django.conf import settings
from django.contrib.auth import get_user_model

from superapp.apps.admin_portal.audit import Category, Result, record
from superapp.apps.admin_portal.settings_groups.models.general_settings import GeneralSettings
from superapp.apps.showcase.models import Invoice, Payment

if not os.environ.get("DATABASE_PATH"):
    raise SystemExit("Stage the screenshots on a copy of the database: set DATABASE_PATH (see this file's docstring).")

admin = get_user_model().objects.get_by_natural_key(settings.DEFAULT_LOGIN_EMAIL)
here = {"actor": admin, "source_address": "127.0.0.1"}
payment = Payment.objects.filter(status="succeeded").first()
invoice = Invoice.objects.order_by("-created").first()

record("auth.sign_in_failed", category=Category.SIGN_IN, actor_label="finance@example.com", result=Result.FAILED,
       source_address="203.0.113.24")  # fmt: skip
record("auth.sign_in", category=Category.SIGN_IN, **here)
record(f"{payment.customer._meta.label_lower}.change", category=Category.CHANGE, obj=payment.customer,
       details={"fields": ["Phone", "Tags"]}, **here)  # fmt: skip
record(f"{invoice._meta.label_lower}.create", category=Category.CHANGE, obj=invoice, details={"fields": []}, **here)
record("settings.changed", category=Category.CHANGE, obj=GeneralSettings.load(), object_label=GeneralSettings.label(),
       details={"group": GeneralSettings.key(), "fields": ["Support email"]}, **here)  # fmt: skip
record("showcase.payment_refunded", obj=payment, details={"amount": str(payment.amount), "currency": payment.currency,
       "reason": "requested_by_customer", "summary": f"{payment.amount} {payment.currency} · Requested by the customer"},
       **here)  # fmt: skip
record("data.export", category=Category.EXPORT, object_type=payment._meta.label_lower, object_label="Payments",
       details={"format": "csv", "rows": 1240}, **here)  # fmt: skip
print("Staged 7 audit events.")
