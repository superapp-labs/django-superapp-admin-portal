"""Personal settings (settings/personal/, admin:settings_personal): what everyone signed in chooses for themselves, in
three sections saved by one Save.

    Profile         ProfileForm: a ModelForm of the user model's first and last name, when it has them; a change is
                    recorded in the audit trail (field names only). The sign-in name and the email address are only
                    shown: either is how people sign in (or reset their password), so a stolen session must not
                    change it here. "Change in account settings" leads to the first UNFOLD["ACCOUNT"]["navigation"]
                    page (the authentication component's), which confirms who is asking.
    Appearance      AppearanceForm: mode, density, motion and language (admin_portal.UserPreference, ui/preferences.py);
                    the theme is the project's (SUPERAPP_THEME) and only shown
    Notifications   NotificationsForm: per kind, in the app and by email (admin_portal.NotificationPreference); notify()
                    skips who turned a kind off in the app; email is recorded for a mailer of the project's own
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.forms.models import modelform_factory
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import get_language_info, gettext_lazy
from django.utils.translation import gettext as _
from unfold.admin import ModelAdmin
from unfold.widgets import UnfoldAdminSelectWidget, UnfoldBooleanWidget

from ..notifications.models import Kind
from ..notifications.services import preferences_of, save_preferences
from ..ui import preferences
from ..ui.models import Density, Motion, Theme
from ..ui.pages import Crumb
from ..ui.views import UIPage
from .views import mark_saved, was_saved

if TYPE_CHECKING:
    from django.db.models import Model

PROFILE_FIELDS = ("first_name", "last_name")
PAGE = "personal"
PROFILE_AUDIT_ACTION = "account.profile_changed"
# Each kind's row in Notifications: its name there and what it is.
KINDS = {
    Kind.ACTION_REQUIRED: (
        gettext_lazy("Action required"),
        gettext_lazy("Something you must do, like a failed payout or a verification."),
    ),
    Kind.UPDATE: (gettext_lazy("Updates"), gettext_lazy("News and finished jobs, like an export that is ready.")),
}


class ProfileForm(forms.ModelForm):
    """The person's own name and email address, as the user model checks them."""


def profile_fields(user_model: type[Model]) -> list[str]:
    """The name fields the user model has and lets people edit; never its sign-in name (``USERNAME_FIELD``, whatever
    it is) nor its email address."""
    editable = {field.name for field in user_model._meta.get_fields() if getattr(field, "editable", False)}
    never = {getattr(user_model, "USERNAME_FIELD", "username"), user_model.get_email_field_name()}
    return [name for name in PROFILE_FIELDS if name in editable and name not in never]


def identity_rows(user: Any, account_links: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The sign-in name and the email address, shown read only; the email (or a sign-in name that is the email) with
    "Change in account settings" when the project has account pages."""
    user_model = get_user_model()
    sign_in, email = user_model.USERNAME_FIELD, user_model.get_email_field_name()
    change = account_links[0]["link"] if account_links else ""
    rows = [
        {
            "label": user_model._meta.get_field(sign_in).verbose_name,
            "value": user.get_username(),
            "hint": _("What you sign in with."),
            "change": change if sign_in == email else "",
        }
    ]
    has_email = any(field.name == email for field in user_model._meta.get_fields())
    if has_email and email != sign_in:
        rows.append(
            {"label": user_model._meta.get_field(email).verbose_name, "value": getattr(user, email, ""), "hint": "",
             "change": change}
        )  # fmt: skip
    return rows


def profile_form_class(request: HttpRequest) -> type[forms.ModelForm] | None:
    """The profile's ModelForm with the admin's widgets, or None when the user model has none of those fields."""
    from ..sites import superapp_admin_site  # noqa: PLC0415

    user_model = get_user_model()
    fields = profile_fields(user_model)
    if not fields:
        return None
    admin = ModelAdmin(user_model, superapp_admin_site)

    def formfield(db_field: Any, **kwargs: Any) -> Any:
        return admin.formfield_for_dbfield(db_field, request, **kwargs)

    return modelform_factory(user_model, form=ProfileForm, fields=fields, formfield_callback=formfield)


def language_choices() -> list[tuple[str, str]]:
    found = [("", gettext_lazy("The browser's language"))]
    for code, name in settings.LANGUAGES:
        try:
            found.append((code, get_language_info(code)["name_local"].capitalize()))
        except KeyError:
            found.append((code, str(name)))
    return found


# The radio buttons of the mode cards and the segmented controls: the label is what people see and click.
HIDDEN_RADIO = forms.RadioSelect(attrs={"class": "el-sr"})


class AppearanceForm(forms.Form):
    """Mode, density, motion and language: the person's preferences (saved by ui/preferences.save)."""

    theme = forms.ChoiceField(label=gettext_lazy("Mode"), choices=Theme.choices, widget=HIDDEN_RADIO)
    density = forms.ChoiceField(label=gettext_lazy("Density"), choices=Density.choices, widget=HIDDEN_RADIO)
    motion = forms.ChoiceField(
        label=gettext_lazy("Motion"),
        choices=Motion.choices,
        widget=HIDDEN_RADIO,
        help_text=gettext_lazy("Reduced: no movement that isn't needed, whatever the system says."),
    )
    language = forms.ChoiceField(
        label=gettext_lazy("Language"), choices=(), required=False, widget=UnfoldAdminSelectWidget
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["language"].choices = language_choices()

    @staticmethod
    def initial_for(user: Any) -> dict[str, str]:
        """The stored preferences, a blank one shown as what applies (System, Comfortable)."""
        stored = preferences.stored(user)
        return {
            "theme": stored.get("theme") or Theme.SYSTEM,
            "density": stored.get("density") or Density.COMFORTABLE,
            "motion": stored.get("motion") or Motion.SYSTEM,
            "language": stored.get("language", ""),
        }


class NotificationsForm(forms.Form):
    """Per kind of notification: in the app and by email (two boxes each)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for kind in Kind:
            for channel, label in (("in_app", _("In the app")), ("email", _("By email"))):
                self.fields[f"{kind.value}_{channel}"] = forms.BooleanField(
                    label=label, required=False, widget=UnfoldBooleanWidget
                )

    @staticmethod
    def initial_for(user: Any) -> dict[str, bool]:
        return {
            f"{kind}_{channel}": value
            for kind, channels in preferences_of(user).items()
            for channel, value in channels.items()
        }

    def kinds(self) -> list[dict[str, Any]]:
        """One row per kind: its name, what it is, its two boxes."""
        return [
            {"label": KINDS[kind][0], "hint": KINDS[kind][1],
             "in_app": self[f"{kind.value}_in_app"], "email": self[f"{kind.value}_email"]}
            for kind in Kind
        ]  # fmt: skip

    def choices(self) -> dict[str, dict[str, bool]]:
        data = self.cleaned_data
        return {
            kind.value: {"in_app": data[f"{kind.value}_in_app"], "email": data[f"{kind.value}_email"]} for kind in Kind
        }


class PersonalSettingsPage(UIPage):
    """The signed-in person's own settings: profile, appearance and notifications, one Save."""

    title = gettext_lazy("Personal settings")
    summary = gettext_lazy("Only you see and change these.")
    permission = None  # everyone the admin lets in
    template_name = "admin_portal/settings_groups/personal.html"

    def get_breadcrumbs(self) -> list[Crumb]:
        return [Crumb(gettext_lazy("Settings"), reverse("admin:settings"))]

    def get_forms(self, data: Any = None) -> dict[str, forms.BaseForm | None]:
        user = self.request.user
        profile_class = profile_form_class(self.request)
        return {
            "profile": profile_class(data, instance=user, prefix="profile") if profile_class else None,
            "appearance": AppearanceForm(data, initial=AppearanceForm.initial_for(user), prefix="appearance"),
            "notifications": NotificationsForm(
                data, initial=NotificationsForm.initial_for(user), prefix="notifications"
            ),
        }

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        from .. import themes  # noqa: PLC0415

        context = super().get_context_data(**kwargs)
        context.update(
            forms=kwargs.get("forms") or self.get_forms(),
            identity=identity_rows(self.request.user, context.get("account_links") or []),
            project_theme=themes.active(),
            status=kwargs.get("status") or ("saved" if was_saved(self.request, PAGE) else ""),
        )
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        bound = self.get_forms(request.POST)
        if not all(form.is_valid() for form in bound.values() if form is not None):
            messages.error(request, _("Your settings were not saved: check the fields below."))
            return self.render_to_response(self.get_context_data(forms=bound, status="failed"), status=400)
        language_before = preferences.stored(request.user).get("language", "")
        with transaction.atomic():
            profile = bound["profile"]
            if profile is not None and profile.has_changed():
                profile.save()
                self.record_profile(request, profile)
            preferences.save(request.user, request=request, **bound["appearance"].cleaned_data)
            save_preferences(request.user, bound["notifications"].choices())
        mark_saved(request, PAGE)
        messages.success(request, _("Settings saved"))
        response = HttpResponseRedirect(reverse("admin:settings_personal"))
        language = bound["appearance"].cleaned_data["language"]
        if language != language_before:  # the browser's cookie follows (LocaleMiddleware reads it before sign-in)
            if language:
                response.set_cookie(
                    settings.LANGUAGE_COOKIE_NAME, language, secure=request.is_secure(), httponly=True, samesite="Lax"
                )
            else:
                response.delete_cookie(settings.LANGUAGE_COOKIE_NAME, samesite="Lax")
        return response

    @staticmethod
    def record_profile(request: HttpRequest, form: forms.ModelForm) -> None:
        from ..audit import record  # noqa: PLC0415

        labels = [str(form.fields[name].label) for name in form.changed_data]
        record(PROFILE_AUDIT_ACTION, request=request, obj=request.user, details={"fields": labels})
