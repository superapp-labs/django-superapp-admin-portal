"""Invoices as Stripe does them: the services (finalise, pay, void, uncollectible, credit notes, duplicate) and the
admin's flows (the editor with its line items and review, the status wizard, the credit note page)."""

from __future__ import annotations

import json
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from superapp.apps.admin_portal.audit.models import AuditEvent
from superapp.apps.admin_portal.sites import superapp_admin_site

from ..admin.invoice import InvoiceAdmin

from ..models import CreditNote, Invoice, InvoiceLine, InvoiceStatus
from ..services import invoices
from . import fixtures

EDITOR = {"X-UI-Editor": "1", "HX-Request": "true"}
DRAWER = {"HX-Request": "true", "X-UI-Container": "drawer"}
DIALOG = {"HX-Request": "true", "X-UI-Container": "dialog"}


def draft(*amounts: str, **fields) -> Invoice:
    invoice = Invoice.objects.create(customer=fields.pop("customer", None) or fixtures.customer(), **fields)
    for i, amount in enumerate(amounts):
        InvoiceLine.objects.create(invoice=invoice, description=f"Item {i}", unit_amount=Decimal(amount))
    invoices.recalculate_total(invoice)
    invoice.refresh_from_db()
    return invoice


def actions() -> list[str]:
    events = AuditEvent.objects.filter(action__startswith="showcase.invoice").order_by("id")
    return list(events.values_list("action", flat=True))


class FinaliseTests(TestCase):
    def test_a_draft_has_no_number_until_finalised(self):
        invoice = draft("100.00")
        self.assertIsNone(invoice.number)
        done = invoices.finalize(invoice.pk)
        self.assertEqual((done.status, done.number), (InvoiceStatus.OPEN, "ACME-0001"))
        self.assertIsNotNone(done.due_date)
        self.assertIsNotNone(done.finalized_at)
        self.assertEqual(actions(), ["showcase.invoice_finalized"])

    def test_finalise_and_send_records_both(self):
        invoices.finalize(draft("10.00").pk, send=True)
        self.assertEqual(actions(), ["showcase.invoice_finalized", "showcase.invoice_sent"])

    def test_nothing_to_finalise_without_an_item(self):
        with self.assertRaises(ValidationError):
            invoices.finalize(draft().pk)


class PaymentTests(TestCase):
    def setUp(self):
        self.invoice = invoices.finalize(draft("100.00").pk)

    def test_a_partial_payment_then_the_rest(self):
        invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("40.00"), method="Cash"))
        self.invoice.refresh_from_db()
        self.assertEqual((self.invoice.status, self.invoice.amount_due), (InvoiceStatus.OPEN, Decimal("60.00")))
        invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("60.00"), method="Cash"))
        self.invoice.refresh_from_db()
        self.assertEqual((self.invoice.status, self.invoice.amount_due), (InvoiceStatus.PAID, Decimal("0.00")))
        self.assertEqual(actions()[-1], "showcase.invoice_paid")

    def test_more_than_is_owed(self):
        with self.assertRaises(ValidationError):
            invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("100.01"), method="Cash"))

    def test_from_the_credit_balance(self):
        owner = self.invoice.customer
        owner.balance = Decimal("-30.00")
        owner.save()
        self.assertEqual(invoices.credit_balance(owner), Decimal("30.00"))
        invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("30.00"), from_balance=True))
        owner.refresh_from_db()
        self.assertEqual(owner.balance, Decimal("0.00"))
        with self.assertRaises(ValidationError):
            invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("1.00"), from_balance=True))

    def test_void_and_uncollectible(self):
        self.assertEqual(invoices.mark_uncollectible(self.invoice.pk).status, InvoiceStatus.UNCOLLECTIBLE)
        self.assertEqual(invoices.void(self.invoice.pk, note="Mistake").status, InvoiceStatus.VOID)
        with self.assertRaises(ValidationError):
            invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("1.00"), method="Cash"))


class CreditNoteServiceTests(TestCase):
    def test_a_credit_note_lowers_what_is_owed_and_can_settle_it(self):
        invoice = invoices.finalize(draft("100.00", "50.00").pk)
        first, second = invoice.lines.order_by("pk")
        note = invoices.issue_credit_note(invoice.pk, reason="order_change",
                                          lines=[invoices.CreditLine(first, 1, Decimal("100.00"))])  # fmt: skip
        self.assertEqual(note.number, "ACME-0001-CN-01")
        invoice.refresh_from_db()
        self.assertEqual((invoice.amount_credited, invoice.amount_due), (Decimal("100.00"), Decimal("50.00")))
        invoices.issue_credit_note(invoice.pk, reason="other", lines=[invoices.CreditLine(second, 1, Decimal("50.00"))])
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, InvoiceStatus.PAID)

    def test_not_on_a_draft_and_not_more_than_the_invoice(self):
        invoice = draft("10.00")
        with self.assertRaises(ValidationError):
            invoices.issue_credit_note(invoice.pk, reason="other",
                                       lines=[invoices.CreditLine(invoice.lines.get(), 1, Decimal("10.00"))])  # fmt: skip


class MassChangeTests(TestCase):
    def test_there_is_no_mass_change_page_that_skips_the_invoices_rules(self):
        """django-mass-edit's page took the first row's form for every row: a draft first, and a paid invoice's memo
        changed with no audit event. The portal no longer mounts it."""
        paid = invoices.finalize(draft("10.00").pk)
        invoices.pay(paid.pk, invoices.Payment(amount=Decimal("10.00"), method="Cash"))
        billing = fixtures.staff("billing@example.com", "showcase.view_invoice", "showcase.change_invoice")
        self.client.force_login(billing)
        url = f"/portal/showcase/invoice-masschange/{draft('5.00').pk},{paid.pk}/"
        response = self.client.post(url, {"_mass_change": ["memo"], "memo": "Rewritten"})
        self.assertEqual(response.status_code, 404)
        paid.refresh_from_db()
        self.assertEqual(paid.memo, "")


class ImportExportTests(TestCase):
    """Invoices import and export with django-import-export's resource of every field, held to what the person may
    do in InvoiceAdmin (admin_portal's ui/exchange_access.py)."""

    def setUp(self):
        rights = ("showcase.view_invoice", "showcase.add_invoice", "showcase.change_invoice", "showcase.view_customer")
        self.client.force_login(fixtures.staff("billing@example.com", *rights))

    def _preview(self, text):
        rows = SimpleUploadedFile("rows.csv", text.encode())
        upload = {"format": "0", "resource": "0", "import_file": rows}
        return self.client.post(reverse("admin:showcase_invoice_import"), upload)

    def test_an_editor_cant_import_a_status_or_a_paid_invoices_memo(self):
        """The status is set by the services only; a paid invoice's memo is read-only too (InvoiceAdmin)."""
        paid = invoices.finalize(draft("10.00").pk)
        invoices.pay(paid.pk, invoices.Payment(amount=Decimal("10.00"), method="Cash"))
        unpaid = invoices.finalize(draft("100.00").pk)
        rows = f"id,status,memo\n{paid.pk},open,Paid?\n{unpaid.pk},paid,\n{unpaid.pk},open,Thanks\n"
        preview = self._preview(rows)
        problems = {row.number: set(row.error_dict) for row in preview.context["result"].invalid_rows}
        self.assertEqual(problems, {1: {"status", "memo"}, 2: {"status"}})
        confirm = preview.context["confirm_form"]
        confirmed = {name: confirm[name].value() for name in confirm.fields}
        self.client.post(reverse("admin:showcase_invoice_process_import"), confirmed)
        paid.refresh_from_db()
        unpaid.refresh_from_db()
        self.assertEqual((paid.status, paid.memo), (InvoiceStatus.PAID, ""))
        self.assertEqual((unpaid.status, unpaid.memo), (InvoiceStatus.OPEN, "Thanks"))

    def test_values_go_through_the_invoice_form(self):
        """A customer that isn't one, a currency that isn't offered: refused as the form refuses them."""
        invoice = draft("5.00")
        rows = f"id,customer,currency\n{invoice.pk},999999,EUR\n{invoice.pk},{invoice.customer_id},XXX\n"
        problems = {row.number: set(row.error_dict) for row in self._preview(rows).context["result"].invalid_rows}
        self.assertEqual(problems, {1: {"customer"}, 2: {"currency"}})

    def test_the_export_has_the_invoices_fields(self):
        response = self.client.post(reverse("admin:showcase_invoice_export"), {
            "format": "0", "resource": "0", "invoiceresource_id": "on", "invoiceresource_status": "on",
        })  # fmt: skip
        self.assertEqual(response.status_code, 200)


class DuplicateServiceTests(TestCase):
    def test_a_new_draft_with_the_same_items(self):
        invoice = invoices.finalize(draft("10.00", "20.00", memo="Thanks").pk)
        copy = invoices.duplicate(invoice)
        self.assertEqual((copy.status, copy.number, copy.memo), (InvoiceStatus.DRAFT, None, "Thanks"))
        self.assertEqual(list(copy.lines.values_list("unit_amount", flat=True).order_by("pk")),
                         [Decimal("10.00"), Decimal("20.00")])  # fmt: skip
        self.assertEqual(copy.total, Decimal("30.00"))


class EditorFlowTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.owner = fixtures.customer()

    def form(self, **fields):
        return {"customer": self.owner.pk, "currency": "EUR", "days_until_due": 30, "memo": "", "footer": "",
                "lines-TOTAL_FORMS": 0, "lines-INITIAL_FORMS": 0, "lines-MIN_NUM_FORMS": 0,
                "lines-MAX_NUM_FORMS": 1000, **fields}  # fmt: skip

    def test_the_customer_creates_a_draft_then_an_item_is_saved_with_it(self):
        add = reverse("admin:showcase_invoice_add")
        self.assertTemplateUsed(self.client.get(add), "ui/editor/editor.html")
        created = self.client.post(add, self.form(_ui_editor="autosave"), headers=EDITOR).json()
        invoice = Invoice.objects.get()
        self.assertEqual((invoice.status, invoice.number), (InvoiceStatus.DRAFT, None))
        self.assertEqual(created["url"], reverse("admin:showcase_invoice_editor", args=(invoice.pk,)))

        line = {"lines-TOTAL_FORMS": 1, "lines-0-description": "Design retainer", "lines-0-quantity": 1,
                "lines-0-unit_amount": "1200.00", "lines-0-invoice": invoice.pk}  # fmt: skip
        saved = self.client.post(created["url"], self.form(_ui_editor="autosave", **line), headers=EDITOR).json()
        self.assertTrue(saved["ok"])
        self.assertIn("Design retainer", saved["lines"])
        self.assertIn("€1,200.00", saved["lines"])
        invoice.refresh_from_db()
        self.assertEqual(invoice.total, Decimal("1200.00"))

    def test_a_line_whose_pk_is_0_is_a_saved_line_and_in_the_preview(self):
        invoice = draft(customer=self.owner)
        InvoiceLine.objects.create(pk=0, invoice=invoice, description="Setup fee", unit_amount=Decimal("5.00"))
        editor = self.client.get(reverse("admin:showcase_invoice_editor", args=(invoice.pk,))).content.decode()
        self.assertRegex(editor, r'data-ed-line="0"[^>]* data-saved')
        line = {"lines-TOTAL_FORMS": 1, "lines-INITIAL_FORMS": 1, "lines-0-id": 0, "lines-0-invoice": invoice.pk,
                "lines-0-description": "Setup fee", "lines-0-quantity": 1, "lines-0-unit_amount": "5.00"}  # fmt: skip
        preview_url = reverse("admin:showcase_invoice_preview", args=(invoice.pk, "pdf"))
        preview = self.client.post(preview_url, self.form(**line))
        self.assertEqual([str(item) for item in preview.context["lines"]], ["Setup fee"])  # unchanged, still there

    def test_a_line_with_errors_comes_back_open(self):
        invoice = draft(customer=self.owner)
        line = {"lines-TOTAL_FORMS": 1, "lines-0-description": "", "lines-0-quantity": 1, "lines-0-unit_amount": "5"}
        url = reverse("admin:showcase_invoice_editor", args=(invoice.pk,))
        answer = self.client.post(url, self.form(_ui_editor="autosave", **line), headers=EDITOR)
        self.assertEqual(answer.status_code, 400)
        self.assertIn("Item name can&#x27;t be empty.", answer.json()["form"])

    def test_the_catalogue_finds_prices_in_the_invoice_currency_in_constant_queries(self):
        url = reverse("admin:showcase_invoice_catalogue")
        fixtures.price("29.00", name="Starter")
        self.client.get(url)  # warm: what the shell keeps per process or session
        with CaptureQueriesContext(connection) as few:
            self.client.get(url, {"q": "", "currency": "EUR"})
        for i in range(5):
            fixtures.price(f"{40 + i}.00", name=f"Plan {i}")
        with CaptureQueriesContext(connection) as many:
            answer = self.client.get(url, {"q": "", "currency": "EUR"})
        self.assertEqual(len(many), len(few))
        self.assertContains(answer, "Plan 4")
        self.assertNotContains(self.client.get(url, {"q": "", "currency": "USD"}), "Starter")

    def test_review_finalises_and_sending_is_a_choice(self):
        invoice = draft("100.00", customer=self.owner)
        url = reverse("admin:showcase_invoice_review", args=(invoice.pk,))
        dialog = self.client.get(url, headers=DIALOG)
        self.assertContains(dialog, "Review €100.00 invoice for Jane Diaz")
        self.assertContains(dialog, 'value="finalize" checked')  # sending is never the default
        done = self.client.post(url, {"mode": "finalize"}, headers=DIALOG)
        self.assertEqual(done["HX-Redirect"], reverse("admin:showcase_invoice_change", args=(invoice.pk,)))
        invoice.refresh_from_db()
        self.assertEqual((invoice.status, invoice.number), (InvoiceStatus.OPEN, "ACME-0001"))
        self.assertNotIn("showcase.invoice_sent", actions())

    def test_a_finalised_invoice_stays_off_the_editor(self):
        invoice = invoices.finalize(draft("10.00", customer=self.owner).pk)
        url = reverse("admin:showcase_invoice_editor", args=(invoice.pk,))
        self.assertRedirects(self.client.get(url), reverse("admin:showcase_invoice_change", args=(invoice.pk,)),
                             fetch_redirect_response=False)  # fmt: skip

    def test_duplicate_opens_the_copy_in_the_editor(self):
        invoice = invoices.finalize(draft("10.00", customer=self.owner).pk)
        answer = self.client.post(reverse("admin:showcase_invoice_duplicate", args=(invoice.pk,)))
        copy = Invoice.objects.exclude(pk=invoice.pk).get()
        self.assertRedirects(answer, reverse("admin:showcase_invoice_editor", args=(copy.pk,)),
                             fetch_redirect_response=False)  # fmt: skip


class StatusWizardTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.invoice = invoices.finalize(draft("100.00").pk)
        self.url = reverse("admin:showcase_invoice_wizard", args=(self.invoice.pk, "status"))

    def test_mark_as_paid_with_an_outside_payment(self):
        step2 = self.client.get(f"{self.url}?mark-status=paid", headers=DRAWER)
        self.assertContains(step2, "Change invoice status · Step 2 of 2")  # no credit: no "how" step
        self.assertContains(step2, "€100.00 payment applied")  # the summary
        done = self.client.post(self.url, {
            "_wizard_step": "payment", "_wizard_go": "confirm", "mark-status": "paid", "payment-amount": "100.00",
            "payment-paid_on": "2026-12-01", "payment-method": "Cash",
        }, headers=DRAWER)  # fmt: skip
        self.assertEqual(done.status_code, 204)
        self.assertIn("ui:saved", json.loads(done["HX-Trigger"]))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, InvoiceStatus.PAID)
        self.assertIn("showcase.invoice_payment_applied", actions())

    def test_a_payment_type_is_required_and_not_in_the_future(self):
        answer = self.client.post(self.url, {
            "_wizard_step": "payment", "_wizard_go": "confirm", "mark-status": "paid", "payment-amount": "100.00",
            "payment-paid_on": "2999-01-01", "payment-method": "",
        }, headers=DRAWER)  # fmt: skip
        self.assertEqual(answer.status_code, 422)
        self.assertContains(answer, "Enter a payment type.", status_code=422)
        self.assertContains(answer, "The payment can&#x27;t be in the future.", status_code=422)

    def test_with_credit_the_wizard_asks_how(self):
        self.invoice.customer.balance = Decimal("-30.00")
        self.invoice.customer.save()
        step2 = self.client.get(f"{self.url}?mark-status=paid", headers=DRAWER)
        self.assertContains(step2, "Step 2 of 3")
        self.assertContains(step2, "€30.00 of credit is available.")
        done = self.client.post(self.url, {
            "_wizard_step": "balance", "_wizard_go": "confirm", "mark-status": "paid", "how-method": "balance",
            "balance-amount": "30.00",
        }, headers=DRAWER)  # fmt: skip
        self.assertEqual(done.status_code, 204)
        self.invoice.refresh_from_db()
        self.assertEqual((self.invoice.status, self.invoice.amount_due), (InvoiceStatus.OPEN, Decimal("70.00")))

    def test_void_warns_and_closes_the_invoice(self):
        step2 = self.client.get(f"{self.url}?mark-status=void", headers=DRAWER)
        self.assertContains(step2, "Voiding is permanent.")
        self.client.post(self.url, {"_wizard_step": "void", "_wizard_go": "confirm", "mark-status": "void"},
                         headers=DRAWER)  # fmt: skip
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, InvoiceStatus.VOID)

    def test_a_paid_invoice_has_no_status_to_change(self):
        invoices.pay(self.invoice.pk, invoices.Payment(amount=Decimal("100.00"), method="Cash"))
        answer = self.client.get(self.url, headers=DRAWER)
        self.assertContains(answer, "Only open and uncollectible invoices can change status.")


class CreditNotePageTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.invoice = invoices.finalize(draft("100.00", "50.00").pk)
        self.url = reverse("admin:showcase_invoice_credit_note", args=(self.invoice.pk,))
        self.lines = list(self.invoice.lines.order_by("pk"))

    def items(self, *picked):
        data = {"items-TOTAL_FORMS": 2, "items-INITIAL_FORMS": 2}
        for i, line in enumerate(self.lines):
            data |= {f"items-{i}-line": line.pk, f"items-{i}-quantity": 1, f"items-{i}-amount": str(line.amount)}
            if i in picked:
                data[f"items-{i}-pick"] = "on"
        return data

    def test_the_page(self):
        page = self.client.get(self.url)
        self.assertContains(page, "Issue a credit note")
        self.assertContains(page, "Amount due after credit note")
        self.assertContains(page, "Item 1")

    def test_the_reason_is_required_and_errors_repeat_in_the_footer(self):
        answer = self.client.post(self.url, {"reason": "", **self.items(0)})
        self.assertEqual(answer.status_code, 422)
        self.assertContains(answer, "Reason is required.", count=2, status_code=422)  # under the field, in the footer
        self.assertFalse(CreditNote.objects.exists())

    def test_the_ticked_items_are_credited_then_the_invoice(self):
        answer = self.client.post(self.url, {"reason": "order_change", **self.items(1)})
        self.assertRedirects(answer, reverse("admin:showcase_invoice_change", args=(self.invoice.pk,)),
                             fetch_redirect_response=False)  # fmt: skip
        note = CreditNote.objects.get()
        self.assertEqual(note.total, Decimal("50.00"))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.amount_due, Decimal("100.00"))

    def test_only_finalised_invoices(self):
        invoice = draft("10.00")
        page = self.client.get(reverse("admin:showcase_invoice_credit_note", args=(invoice.pk,)))
        self.assertEqual(page.status_code, 302)

    def test_only_who_may_change_invoices(self):
        self.client.force_login(fixtures.staff("viewer@example.com", "showcase.view_invoice"))
        self.assertEqual(self.client.get(self.url).status_code, 403)


class RecordPageTests(fixtures.FreshCache, TestCase):
    """The invoice's page: its actions by status (as Stripe's), the lines with their currency, the timeline."""

    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())

    def actions(self, invoice):
        from superapp.apps.admin_portal.ui.record_actions import header_actions, object_actions, row_menu

        request = self.client.get(reverse("admin:showcase_invoice_change", args=(invoice.pk,))).wsgi_request
        admin = InvoiceAdmin(Invoice, superapp_admin_site)
        found = object_actions(admin, request, invoice)
        header = header_actions(found)
        menu = {str(section.heading): [str(a.label) for a in section.actions] for section in header.menu}
        rows = [str(a.label) for section in row_menu(admin, request, invoice) for a in section.actions]
        return {str(a.label): a for a in found}, [str(b.label) for b in header.buttons], menu, rows

    def test_a_draft(self):
        invoice = draft("10.00")
        found, buttons, menu, rows = self.actions(invoice)
        self.assertEqual(buttons, ["Edit draft", "Send invoice"])
        self.assertEqual(found["Edit draft"].url, reverse("admin:showcase_invoice_editor", args=(invoice.pk,)))
        self.assertEqual((found["Send invoice"].container, found["Send invoice"].size), ("dialog", "lg"))
        self.assertTrue(found["Send invoice"].url.endswith("/review/?mode=send"))
        self.assertEqual(menu["Actions"], ["Duplicate invoice", "View history"])
        self.assertEqual(found["Duplicate invoice"].attrs["data-ui-pending"], "Duplicating…")
        self.assertIn("Delete draft invoice", rows)  # the row's "…" offers the same

    def test_an_open_invoice(self):
        invoice = invoices.finalize(draft("10.00").pk)
        found, buttons, menu, rows = self.actions(invoice)
        self.assertEqual(buttons, ["Edit invoice", "Send invoice"])
        self.assertEqual(found["Edit invoice"].container, "drawer")  # the memo and the footer
        self.assertEqual(menu["Change invoice status"], ["Mark as paid", "Void invoice", "Mark uncollectible"])
        self.assertEqual(menu["Issue credit"], ["Issue a credit note"])
        self.assertEqual(found["Void invoice"].container, "drawer")
        self.assertNotIn("Delete invoice", found)  # a finalised invoice is voided, never deleted
        self.assertIn("Mark as paid", rows)

    def test_paid_and_void(self):
        paid = invoices.finalize(draft("10.00").pk)
        invoices.pay(paid.pk, invoices.Payment(amount=Decimal("10.00"), method="Cash"))
        found, buttons, menu, _rows = self.actions(Invoice.objects.get(pk=paid.pk))
        self.assertEqual(buttons, ["Edit invoice"])
        self.assertEqual(found["Edit invoice"].disabled_reason, "A paid invoice can't be edited.")
        self.assertNotIn("Change invoice status", menu)
        void = invoices.void(invoices.finalize(draft("10.00").pk).pk)
        found, buttons, menu, _rows = self.actions(void)
        self.assertEqual(buttons, [])
        self.assertEqual(list(menu), ["Actions"])

    def test_edit_on_a_draft_opens_the_editor_and_only_drafts_are_deleted(self):
        invoice = draft("10.00")
        url = reverse("admin:showcase_invoice_change", args=(invoice.pk,))
        answer = self.client.get(f"{url}?_edit=1", headers=DRAWER)
        self.assertEqual(answer["HX-Redirect"], reverse("admin:showcase_invoice_editor", args=(invoice.pk,)))
        form = self.client.get(f"{url}?_edit=1").wsgi_request  # noqa: F841 - the page form below
        admin = InvoiceAdmin(Invoice, superapp_admin_site)
        self.assertIn("status", admin.get_readonly_fields(form, invoice))  # only the services change it
        opened = invoices.finalize(invoice.pk)
        memo = self.client.get(f"{url}?_fieldset=memo-and-footer", headers=DRAWER)
        self.assertEqual(memo.status_code, 200)  # a finalised invoice's memo: the drawer's section form
        self.assertEqual(self.client.get(reverse("admin:showcase_invoice_delete", args=(opened.pk,))).status_code, 403)

    def test_the_lines_show_their_currency(self):
        invoice = invoices.finalize(draft("290.00").pk)
        page = self.client.get(reverse("admin:showcase_invoice_change", args=(invoice.pk,)))
        self.assertGreaterEqual(page.content.decode().count("€290.00"), 2)  # the unit price and the amount

    def test_status_changes_show_in_the_timeline(self):
        from superapp.apps.admin_portal.ui.timeline import timeline

        invoice = invoices.finalize(draft("100.00").pk)
        invoices.pay(invoice.pk, invoices.Payment(amount=Decimal("100.00"), method="Cash", reference="0042"))
        request = self.client.get("/").wsgi_request
        entries = {entry.title: str(entry.body) for entry in timeline(request, invoice)}
        self.assertEqual(entries["Payment applied to invoice"], "€100.00 · Cash · Ref. 0042")
        self.assertIn("Invoice paid", entries)
        self.assertTrue(entries["Invoice finalised"].startswith("ACME-0001 · €100.00 due "))

    def test_create_invoice_from_a_customer_opens_the_editor(self):
        owner = fixtures.customer()
        page = self.client.get(reverse("admin:showcase_customer_change", args=(owner.pk,))).content.decode()
        add = reverse("admin:showcase_invoice_add") + f"?customer={owner.pk}"
        self.assertIn(f'href="{add}" data-no-prefetch', page)  # the invoices module's "+": a page, not the drawer
        editor = self.client.get(add)
        self.assertTemplateUsed(editor, "ui/editor/editor.html")
        self.assertContains(editor, f'<option value="{owner.pk}" selected>')
        self.assertFalse(editor.context["adminform"].form.fields["customer"].disabled)  # still a choice: saves post it


class DeleteTests(fixtures.FreshCache, TestCase):
    """Only drafts are deleted, through Django's own confirmations: a finalised invoice is listed as protected."""

    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.changelist = reverse("admin:showcase_invoice_changelist")

    def bulk(self, *invoices_, confirm=False):
        data = {"action": "delete_selected", "_selected_action": [i.pk for i in invoices_]}
        return self.client.post(self.changelist, {**data, "post": "yes"} if confirm else {**data, "index": 0})

    def test_a_mixed_selection_deletes_nothing_and_names_the_finalised_one(self):
        first, second = draft("10.00"), invoices.finalize(draft("20.00").pk)
        asked = self.bulk(first, second)
        self.assertContains(asked, "ACME-0001")
        self.assertContains(asked, "finalised: void it instead")
        self.assertNotContains(asked, "doesn&#x27;t have permission")  # the reason is the rule, not a permission
        self.bulk(first, second, confirm=True)
        self.assertEqual(Invoice.objects.count(), 2)

    def test_drafts_only_are_deleted(self):
        first, second = draft("10.00"), draft("20.00")
        answer = self.bulk(first, second, confirm=True)
        self.assertEqual(answer.status_code, 302)
        self.assertFalse(Invoice.objects.exists())

    def test_the_record_s_delete_view(self):
        opened = invoices.finalize(draft("10.00").pk)
        url = reverse("admin:showcase_invoice_delete", args=(opened.pk,))
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
        admin = InvoiceAdmin(Invoice, superapp_admin_site)
        request = self.client.get(self.changelist).wsgi_request
        _deleted, _counts, perms_needed, protected = admin.get_deleted_objects([opened], request)
        self.assertEqual((len(protected), set(perms_needed)), (1, set()))  # the same rule, should the view get there
        self.assertTrue(Invoice.objects.filter(pk=opened.pk).exists())
        drafted = draft("10.00")
        self.client.post(reverse("admin:showcase_invoice_delete", args=(drafted.pk,)), {"post": "yes"})
        self.assertFalse(Invoice.objects.filter(pk=drafted.pk).exists())


class ChangedMeanwhileTests(fixtures.FreshCache, TestCase):
    """The page read the invoice in one status; someone changed it before the save: the locked record decides."""

    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())

    def stale_first(self, stale):
        from unittest import mock

        real = InvoiceAdmin.get_object
        reads = []

        def get_object(admin, request, object_id, from_field=None):
            reads.append(object_id)
            return stale if len(reads) == 1 else real(admin, request, object_id, from_field)

        return mock.patch.object(InvoiceAdmin, "get_object", get_object)

    def test_a_draft_finalised_meanwhile_isn_t_saved_from_the_editor(self):
        invoice = draft("10.00")
        stale = Invoice.objects.get(pk=invoice.pk)
        invoices.finalize(invoice.pk)
        url = reverse("admin:showcase_invoice_editor", args=(invoice.pk,))
        form = {"customer": invoice.customer_id, "currency": "USD", "days_until_due": 7, "memo": "Changed",
                "footer": "", "_ui_editor": "autosave", "lines-TOTAL_FORMS": 0, "lines-INITIAL_FORMS": 0}  # fmt: skip
        with self.stale_first(stale):
            answer = self.client.post(url, form, headers=EDITOR)
        self.assertEqual(answer.status_code, 409)
        invoice.refresh_from_db()
        self.assertEqual((invoice.currency, invoice.memo), ("EUR", ""))

    def test_an_invoice_paid_meanwhile_isn_t_voided(self):
        invoice = invoices.finalize(draft("10.00").pk)
        stale = Invoice.objects.get(pk=invoice.pk)
        invoices.pay(invoice.pk, invoices.Payment(amount=Decimal("10.00"), method="Cash"))
        url = reverse("admin:showcase_invoice_wizard", args=(invoice.pk, "status"))
        with self.stale_first(stale):
            answer = self.client.post(url, {"_wizard_step": "void", "_wizard_go": "confirm", "mark-status": "void"},
                                      headers=DRAWER)  # fmt: skip
        self.assertEqual(answer.status_code, 422)
        self.assertContains(answer, "Only open and uncollectible invoices can change status.", status_code=422)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, InvoiceStatus.PAID)
