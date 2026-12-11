"""The Settings pages (README.md "Settings"; DESIGN_SYSTEM.md §15).

    settings/               SettingsIndexPage (admin:settings): cards under "Personal" and each group's heading, a
                            search across them; ?open=<key> (an older link) goes to that group's page
    settings/personal/      PersonalSettingsPage (admin:settings_personal, personal.py): everyone's own profile,
                            appearance and notifications
    settings/<key>/         SettingsGroupPage (admin:settings_group, also admin:settings_save): one group, its sections,
                            one Save handed to the change handler (changes.py)
    settings/mail/test/     POST: a test mail to the signed-in user

A group needs its view permission to be seen and its change permission to be saved (models/settings_group.py); every
saved change is audited by the change handler.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMessage, get_connection
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from ..ui.pages import Crumb
from ..ui.views import UIPage
from . import changes
from .forms import CLEAR_PREFIX, build_form
from .registry import group_by_key, visible_groups
from .versions import version_of

if TYPE_CHECKING:
    from django import forms

    from .models import SettingsGroup

MAIL_TEST_ACTION = "settings.mail_test"
SAVED = "superapp_settings_saved"  # session: the page whose change was just saved (its "Saved" beside Save)


def group_link(key: str) -> str:
    return reverse("admin:settings_group", args=[key])


def page_link(*open_keys: str, query: str = "") -> str:
    """The first group's page; without one, the Settings index (searched for ``query``). Kept for older callers."""
    if open_keys:
        return group_link(open_keys[0])
    found = reverse("admin:settings")
    return f"{found}?{urlencode({'q': query})}" if query else found


def mark_saved(request: HttpRequest, page: str) -> None:
    """The next showing of ``page`` says "Saved" beside its Save."""
    request.session[SAVED] = page


def was_saved(request: HttpRequest, page: str) -> bool:
    """Whether ``page``'s change was just saved (once)."""
    if request.session.get(SAVED) != page:
        return False
    del request.session[SAVED]
    return True


def haystack(group: type[SettingsGroup]) -> str:
    """What the search looks through: the group's label, description, heading and its fields' labels and help."""
    texts = [group.label(), str(group.settings_description), str(group.settings_section)]
    for heading, description, names in group.fieldsets():
        texts += [heading, description]
        for name in names:
            field = group._meta.get_field(name)
            texts += [str(field.verbose_name), str(field.help_text)]
    return " ".join(texts).casefold()


def _personal_cards() -> list[dict[str, Any]]:
    """The "Personal" section: one card per part of the personal page."""
    page = reverse("admin:settings_personal")
    cards = [
        ("profile", "user", _("Profile"), _("Your name and email address"), _("name email account")),
        ("appearance", "sun", _("Appearance"), _("Mode, density, motion and language"),
         _("light dark system theme compact comfortable reduced language")),
        ("notifications", "bell", _("Notifications"), _("What you hear about, in the app and by email"),
         _("in the app email action required updates")),
    ]  # fmt: skip
    return [
        {
            "key": f"personal-{key}",
            "icon": icon,
            "label": label,
            "description": description,
            "href": f"{page}#{key}",
            "search": f"{label} {description} {words} {_('Personal')}".casefold(),
            "states": [],
        }
        for key, icon, label, description, words in cards
    ]


def _group_card(request: HttpRequest, group: type[SettingsGroup]) -> dict[str, Any]:
    instance = group.load()
    states = [state for state in (instance.state(), changes.handler().state(request, group)) if state]
    if not group.may_change(request.user):
        states.append(_("Read only"))
    return {
        "key": group.key(),
        "icon": group.settings_icon,
        "label": group.label(),
        "description": group.settings_description,
        "href": group_link(group.key()),
        "search": haystack(group),
        "states": states,
    }


class SettingsIndexPage(UIPage):
    """Every setting a person may open, as cards: their own first ("Personal"), then each group under its heading."""

    title = gettext_lazy("Settings")
    permission = None  # everyone the admin lets in has personal settings
    template_name = "admin_portal/settings_groups/index.html"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        opened = [key for key in request.GET.get("open", "").split(",") if key]
        if opened:  # a link from before groups had pages of their own
            return HttpResponseRedirect(group_link(opened[0]))
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        words = query.casefold().split()
        sections = [{"title": _("Personal"), "cards": _personal_cards()}]
        for group in visible_groups(self.request.user):
            title = str(group.settings_section)
            if sections[-1]["title"] != title or len(sections) == 1:
                sections.append({"title": title, "cards": []})
            sections[-1]["cards"].append(_group_card(self.request, group))
        for section in sections:
            section["cards"] = [card for card in section["cards"] if all(word in card["search"] for word in words)]
        context.update(query=query, sections=[section for section in sections if section["cards"]])
        return context


def _group_or_404(request: HttpRequest, key: str) -> type[SettingsGroup]:
    group = group_by_key(key)
    if group is None or not group.is_shown() or not group.may_view(request.user):
        raise Http404
    return group


def _rows(form: forms.ModelForm, names: list[str]) -> list[dict[str, Any]]:
    """The fields of one section, each secret one with its "Remove" box."""
    rows = []
    for name in names:
        if name not in form.fields:
            continue
        clear_name = f"{CLEAR_PREFIX}{name}"
        rows.append({"field": form[name], "clear": form[clear_name] if clear_name in form.fields else None})
    return rows


class SettingsGroupPage(UIPage):
    """One settings group: its sections (heading and description left, fields right) and one Save. Seen with the
    group's view permission (else 404), saved with its change permission (else 403)."""

    template_name = "admin_portal/settings_groups/group.html"
    boost_safe: ClassVar[bool] = False  # unfold's widgets start with the page

    group: type[SettingsGroup]

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if request.user.is_authenticated:
            self.group = _group_or_404(request, kwargs["key"])
        return super().dispatch(request, *args, **kwargs)

    def get_title(self) -> str:
        return self.group.label()

    def get_summary(self) -> str:
        return str(self.group.settings_description)

    def get_breadcrumbs(self) -> list[Crumb]:
        return [Crumb(gettext_lazy("Settings"), reverse("admin:settings"))]

    def get_badges(self) -> list[tuple[str, Any]]:
        instance = self.group.load()
        states = [state for state in (instance.state(), changes.handler().state(self.request, self.group)) if state]
        badges = [("neutral", state) for state in states]
        if not self.group.may_change(self.request.user):
            badges.append(("neutral", gettext_lazy("Read only")))
        return badges

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        from .models import MailSettings  # noqa: PLC0415

        context = super().get_context_data(**kwargs)
        group = self.group
        form = kwargs.get("form") or build_form(group, self.request, group.load())
        may_change = group.may_change(self.request.user)
        context.update(
            group=group,
            form=form,
            sections=[
                {"id": f"section-{n}", "heading": heading, "description": description, "rows": _rows(form, names)}
                for n, (heading, description, names) in enumerate(group.fieldsets(), start=1)
            ],
            may_change=may_change,
            # Only once someone saved it: the row made after migrate has a time too, but nobody chose those values.
            changed_at=form.instance.changed_at if version_of(group._meta.label) else None,
            status=kwargs.get("status") or ("saved" if was_saved(self.request, group.key()) else ""),
            mail_test=group is MailSettings and may_change,
        )
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        group = self.group
        if not group.may_change(request.user):
            raise PermissionDenied
        before = group.load()
        form = build_form(group, request, group.load(), data=request.POST)
        if not form.is_valid():
            messages.error(request, _("%(group)s was not saved: check the fields below.") % {"group": group.label()})
            context = self.get_context_data(form=form, status="failed", **kwargs)
            return self.render_to_response(context, status=400)
        after = form.save(commit=False)
        changed = [name for name in group.value_fields() if getattr(before, name) != getattr(after, name)]
        if not changed:
            messages.info(request, _("Nothing changed in %(group)s.") % {"group": group.label()})
            return HttpResponseRedirect(group_link(group.key()))
        change = changes.SettingsChange(group=group, before=before, after=after, changed=changed, request=request)
        outcome = changes.handler().submit(change)
        if outcome.message:
            (messages.success if outcome.applied else messages.info)(request, outcome.message)
        if outcome.applied:
            mark_saved(request, group.key())
        return HttpResponseRedirect(group_link(group.key()))


def mail_test_view(admin_site: Any) -> Any:
    """POST settings/mail/test/: a test mail to the signed-in user, through the project's mail backend."""
    from ..audit import Result, record  # noqa: PLC0415

    @require_POST
    def view(request: HttpRequest) -> HttpResponse:
        from .models import MailSettings  # noqa: PLC0415

        group = _group_or_404(request, MailSettings.key())
        if not group.may_change(request.user):
            raise PermissionDenied
        to = getattr(request.user, "email", "")
        if not to:
            messages.error(request, _("Your account has no email address to send the test mail to."))
            return HttpResponseRedirect(group_link(group.key()))
        site = admin_site.each_context(request).get("site_title") or ""
        message = EmailMessage(
            subject=_("Test mail from %(site)s") % {"site": site} if site else _("Test mail"),
            body=_("This test mail went out through the mail settings. Nothing else to do."),
            to=[to],
            connection=get_connection(),
        )
        try:
            message.send()
        except Exception as exc:  # noqa: BLE001 - every relay problem is said on the page and in the audit trail
            record(MAIL_TEST_ACTION, request=request, result=Result.FAILED, details={"error": type(exc).__name__})
            messages.error(
                request,
                _("The test mail was not sent: %(error)s") % {"error": str(exc) or type(exc).__name__},
            )
        else:
            record(MAIL_TEST_ACTION, request=request, details={"to": to})
            messages.success(request, _("A test mail went out to %(to)s.") % {"to": to})
        return HttpResponseRedirect(group_link(group.key()))

    return admin_site.admin_view(view)
