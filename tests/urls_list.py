"""The project's URLs plus throwaway admin sites for the theme's list, record and add pages (test_ui_list_stripe)."""

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models import Q
from django.urls import path
from unfold.decorators import display
from unfold.sites import UnfoldAdminSite

from superapp.urls import urlpatterns as project_urlpatterns

from ..admin import SuperAppModelAdmin
from ..ui.pages import QuickFilter


class ListGroupAdmin(SuperAppModelAdmin):
    """Groups with saved views, a filter, a search, a status column and a member count."""

    list_display = ("name", "kind", "id")
    list_filter = ("name",)
    search_fields = ("name",)
    list_per_page = 20
    ui_quick_filters = [
        QuickFilter("editors", "Editors", q=Q(name__startswith="Editor")),
        QuickFilter("readers", "Readers", q=Q(name__startswith="Reader")),
    ]

    @display(description="Kind", label={"Editors": "success", "Readers": "info"})
    def kind(self, obj):
        return ("Editors", "Editor") if obj.name.startswith("Editor") else ("Readers", "Reader")


class TenantGroupAdmin(ListGroupAdmin):
    """Rows scoped per request (as a multi-tenant project scopes them to the active organisation): the request's
    `tenant` is the start of the names it may see. Its views are count cards (a review queue)."""

    ui_view_counts = True

    def get_queryset(self, request):
        return super().get_queryset(request).filter(name__startswith=getattr(request, "tenant", ""))


class UnfoldListGroupAdmin(ListGroupAdmin):
    """Unfold's own list (ui_list = False), with the theme's row menu."""

    ui_list = False


class RailLogEntryAdmin(SuperAppModelAdmin):
    """Admin log entries: their user is a foreign key to a model on the same site (the summary rail links it)."""

    fields = ("action_time", "user", "content_type", "object_repr", "change_message")
    list_display = ("object_repr", "user", "content_type", "action_time")


class HiddenUserLogEntryAdmin(RailLogEntryAdmin):
    """The same, without the user field on the page."""

    fields = ("action_time", "content_type", "object_repr", "change_message")


class AsideLogEntryAdmin(RailLogEntryAdmin):
    """A record page with a fieldset in the summary rail: an editable date and a read-only one."""

    fields = None
    readonly_fields = ("action_time",)
    fieldsets = (
        (None, {"fields": ("object_repr", "change_message")}),
        ("Dates", {"fields": ("action_time", "object_id"), "classes": ("ui-aside",)}),
    )


list_site = UnfoldAdminSite(name="list_test")
list_site.register(Group, ListGroupAdmin)
tenant_site = UnfoldAdminSite(name="tenant_list_test")
tenant_site.register(Group, TenantGroupAdmin)
unfold_list_site = UnfoldAdminSite(name="unfold_list_test")
unfold_list_site.register(Group, UnfoldListGroupAdmin)

rail_site = UnfoldAdminSite(name="rail_test")
rail_site.register(LogEntry, RailLogEntryAdmin)
rail_site.register(get_user_model(), SuperAppModelAdmin)
hidden_rail_site = UnfoldAdminSite(name="hidden_rail_test")
hidden_rail_site.register(LogEntry, HiddenUserLogEntryAdmin)
hidden_rail_site.register(get_user_model(), SuperAppModelAdmin)

aside_site = UnfoldAdminSite(name="aside_test")
aside_site.register(LogEntry, AsideLogEntryAdmin)

urlpatterns = [
    path("list-test/", list_site.urls),
    path("tenant-list-test/", tenant_site.urls),
    path("unfold-list-test/", unfold_list_site.urls),
    path("rail-test/", rail_site.urls),
    path("hidden-rail-test/", hidden_rail_site.urls),
    path("aside-test/", aside_site.urls),
    *project_urlpatterns,
]
