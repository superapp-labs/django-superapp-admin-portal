"""The project's URLs plus throwaway admin sites for the record page (test_record_page): object actions, related
modules, notes and the timeline."""

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.http import HttpResponse
from django.urls import path
from unfold.decorators import action
from unfold.enums import ActionVariant
from unfold.sites import UnfoldAdminSite

from superapp.urls import urlpatterns as project_urlpatterns

from ..admin import SuperAppModelAdmin
from ..ui.admin import confirm_dialog
from ..ui.record_actions import ObjectAction


class ActionsGroupAdmin(SuperAppModelAdmin):
    """Groups with Unfold detail actions of every kind: a primary one, a POST one, a dialog, a destructive one and a
    group of two."""

    post_only_actions = True
    actions_detail = [
        "send",
        "approve",
        "rename",
        "wipe",
        {"title": "Change status", "items": ["open_group", "close_group"]},
    ]
    ui_notes = True

    @action(description="Approve group", variant=ActionVariant.PRIMARY, permissions=["change"])
    def approve(self, request, object_id):
        return HttpResponse("approved")

    @action(description="Send group")
    def send(self, request, object_id):
        return HttpResponse("sent")

    @action(description="Rename group", dialog=confirm_dialog("Rename group?", "Rename group"))
    def rename(self, request, object_id, form=None):
        return HttpResponse("renamed")

    @action(description="Wipe group", variant=ActionVariant.DANGER, permissions=["delete"])
    def wipe(self, request, object_id):
        return HttpResponse("wiped")

    @action(description="Open group")
    def open_group(self, request, object_id):
        return HttpResponse("opened")

    @action(description="Close group")
    def close_group(self, request, object_id):
        return HttpResponse("closed")


class StateGroupAdmin(SuperAppModelAdmin):
    """Actions that follow the record: "Publish" only for a group named "Draft …", disabled for an empty name."""

    def get_object_actions(self, request, obj):
        actions = super().get_object_actions(request, obj)
        if obj.name.startswith("Draft"):
            actions.insert(0, ObjectAction("Publish group", f"/publish/{obj.pk}/", kind="primary", container="post"))
        else:
            actions.insert(0, ObjectAction("Unpublish group", "", disabled_reason="Published groups stay published."))
        return actions


class RelatedUserAdmin(SuperAppModelAdmin):
    list_display = ("username", "email", "is_active")


class PermissionInlineGroupAdmin(SuperAppModelAdmin):
    ui_related = ("user_set",)


actions_site = UnfoldAdminSite(name="record_actions_test")
actions_site.register(Group, ActionsGroupAdmin)
actions_site.register(LogEntry, SuperAppModelAdmin)
state_site = UnfoldAdminSite(name="record_state_test")
state_site.register(Group, StateGroupAdmin)
related_site = UnfoldAdminSite(name="record_related_test")
related_site.register(Group, PermissionInlineGroupAdmin)
related_site.register(get_user_model(), RelatedUserAdmin)
related_site.register(Permission, SuperAppModelAdmin)

urlpatterns = [
    path("record-actions-test/", actions_site.urls),
    path("record-state-test/", state_site.urls),
    path("record-related-test/", related_site.urls),
    *project_urlpatterns,
]
