"""Issue a credit note: a page of the invoice's admin (`<pk>/credit-note/`), as Stripe's (a derived document, full page
in the shell): the invoice it credits, the reason (required), the items to credit with live totals ("Amount due after
credit note"), a memo, an internal note and whether to email it (off by default). Errors show under their fields and
again in the footer; the credit note goes through services/invoices.py, then back to the invoice's page."""

from __future__ import annotations

from typing import Any

from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied, ValidationError
from django.forms import formset_factory
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.audit import record
from superapp.apps.admin_portal.ui.pages import Crumb, PageHeader

from ..forms.invoice import CreditLineForm, CreditNoteForm
from ..models import Invoice
from ..services import invoices
from ..services.money import format_money
from ..statuses import tone_of


class _LineFormSet(formset_factory(CreditLineForm, extra=0)):  # type: ignore[misc]
    """One form per invoice line, each knowing its line (the formset's `lines`)."""

    def __init__(self, *args: Any, lines: list[Any], currency: str, **kwargs: Any) -> None:
        self.lines = lines
        self.currency = currency
        kwargs.setdefault("initial", [
            {"line": line.pk, "pick": True, "quantity": line.quantity, "amount": line.amount} for line in lines
        ])  # fmt: skip
        super().__init__(*args, **kwargs)

    def total_form_count(self) -> int:
        return len(self.lines)

    def get_form_kwargs(self, index: int | None) -> dict[str, Any]:
        line = self.lines[index] if index is not None else self.lines[0]
        return {"line": line, "currency": self.currency}


def credit_note_view(model_admin: Any, request: HttpRequest, object_id: str) -> HttpResponse:
    invoice: Invoice | None = model_admin.get_object(request, unquote(object_id))
    if invoice is None:
        return model_admin._get_obj_does_not_exist_redirect(request, model_admin.opts, object_id)  # type: ignore[no-any-return]
    if not model_admin.has_change_permission(request, invoice):
        raise PermissionDenied
    back = reverse("admin:showcase_invoice_change", args=(invoice.pk,))
    if invoice.status not in invoices.CREDITABLE:
        return HttpResponseRedirect(back)
    lines = list(invoice.lines.all())
    posted = request.method == "POST"
    form = CreditNoteForm(request.POST if posted else None, invoice=invoice)
    items = _LineFormSet(request.POST if posted else None, prefix="items", lines=lines, currency=invoice.currency)
    problems: list[str] = []
    if posted:
        if form.is_valid() and items.is_valid():
            picked = [f for f in items.forms if f.cleaned_data.get("pick")]
            credit = [invoices.CreditLine(f.invoice_line, f.cleaned_data["quantity"], f.cleaned_data["amount"])
                      for f in picked]  # fmt: skip
            try:
                note = invoices.issue_credit_note(
                    invoice.pk, reason=form.cleaned_data["reason"], lines=credit, memo=form.cleaned_data["memo"],
                    note=form.cleaned_data["internal_note"], request=request,
                )  # fmt: skip
            except ValidationError as error:
                problems += error.messages
            else:
                if form.cleaned_data["email"]:
                    to = invoice.customer.email
                    record("showcase.credit_note_sent", request=request, obj=invoice,
                           details={"number": note.number, "to": to,
                                    "summary": _("%(number)s emailed to %(email)s") % {"number": note.number,
                                                                                       "email": to}})  # fmt: skip
                return HttpResponseRedirect(back)
        problems += [str(e) for errors in form.errors.values() for e in errors]
        problems += [str(e) for f in items.forms for errors in f.errors.values() for e in errors]
    title = _("Issue a credit note")
    context = {
        **model_admin.admin_site.each_context(request),
        "opts": model_admin.opts,
        "title": title,
        "original": invoice,
        "invoice": invoice,
        "status_tone": tone_of("invoice", invoice.status),
        "form": form,
        "items": items,
        "rows": [(line_form, line, format_money(line.unit_amount, invoice.currency))
                 for line_form, line in zip(items.forms, lines, strict=True)],  # fmt: skip
        "problems": list(dict.fromkeys(problems)),
        "back": back,
        "amount_due": format_money(invoice.amount_due, invoice.currency),
        "total": format_money(invoice.total, invoice.currency),
        "ui_page": PageHeader(title=title, crumbs=[
            Crumb(_("Invoices"), reverse("admin:showcase_invoice_changelist")),
            Crumb(str(invoice), back),
        ]),
    }  # fmt: skip
    return TemplateResponse(request, "showcase/invoice/credit_note.html", context, status=422 if problems else 200)
