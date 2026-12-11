"""The project's URLs plus throwaway admin sites for the theme's list, record and add pages (test_ui_list_stripe)."""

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
    `tenant` is the start of the names it may see."""

    def get_queryset(self, request):
        return super().get_queryset(request).filter(name__startswith=getattr(request, "tenant", ""))


class UnfoldListGroupAdmin(ListGroupAdmin):
    """Unfold's own list (ui_list = False), with the theme's row menu."""

    ui_list = False


list_site = UnfoldAdminSite(name="list_test")
list_site.register(Group, ListGroupAdmin)
tenant_site = UnfoldAdminSite(name="tenant_list_test")
tenant_site.register(Group, TenantGroupAdmin)
unfold_list_site = UnfoldAdminSite(name="unfold_list_test")
unfold_list_site.register(Group, UnfoldListGroupAdmin)

urlpatterns = [
    path("list-test/", list_site.urls),
    path("tenant-list-test/", tenant_site.urls),
    path("unfold-list-test/", unfold_list_site.urls),
    *project_urlpatterns,
]
