"""The showcase's admin pages: the overview and its fragments, reports and new pricing (README.md "Pages of your
own"); its models' lists and records are the admins in admin/."""

from superapp.apps.admin_portal.ui.views import ui_page

from .views.overview import DismissRecommendationView, OverviewFragmentView, OverviewPage
from .views.pricing import PricingPage
from .views.reports import ReportsPage


def extend_superapp_admin_urlpatterns(main_admin_urlpatterns):
    main_admin_urlpatterns += [
        ui_page(OverviewPage, "showcase/", "showcase_overview"),
        # cacheable: the fragments answer with their own ETag and max-age (the admin would add never_cache).
        ui_page(OverviewFragmentView, "showcase/fragments/<slug:module>/", "showcase_overview_fragment", cacheable=True),
        ui_page(DismissRecommendationView, "showcase/recommendations/dismiss/", "showcase_dismiss_recommendation"),
        ui_page(ReportsPage, "showcase/reports/", "showcase_reports"),
        ui_page(PricingPage, "showcase/pricing/", "showcase_pricing"),
    ]
