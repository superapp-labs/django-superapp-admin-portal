"""The showcase's admin pages: the overview and its fragments, reports and new pricing (README.md "Pages of your
own"); its models' lists and records are the admins in admin/."""

from django.urls import path

from superapp.apps.admin_portal.sites import superapp_admin_site
from superapp.apps.admin_portal.ui.views import ui_page

from .views.overview import DismissRecommendationView, OverviewFragmentView, OverviewPage
from .views.pricing import PricingPage
from .views.reports import ReportsPage


def extend_superapp_admin_urlpatterns(main_admin_urlpatterns):
    main_admin_urlpatterns += [
        ui_page(OverviewPage, "showcase/", "showcase_overview"),
        # cacheable: the admin's own wrapper would add never_cache over the fragment's ETag and max-age.
        path(
            "showcase/fragments/<slug:module>/",
            superapp_admin_site.admin_view(OverviewFragmentView.as_view(), cacheable=True),
            name="showcase_overview_fragment",
        ),
        path(
            "showcase/recommendations/dismiss/",
            superapp_admin_site.admin_view(DismissRecommendationView.as_view()),
            name="showcase_dismiss_recommendation",
        ),
        ui_page(ReportsPage, "showcase/reports/", "showcase_reports"),
        ui_page(PricingPage, "showcase/pricing/", "showcase_pricing"),
    ]
