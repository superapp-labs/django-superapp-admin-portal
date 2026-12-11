"""Notifications: the bell in the top bar, its panel and the Notifications page. Other apps tell people about
something with ``notify()``; see the README's "Notifications" section.

    from superapp.apps.admin_portal.notifications import Kind, notify

    notify(order.owner, _("Payout failed"), body=_("The bank refused it."), kind=Kind.ACTION_REQUIRED,
           level="critical", link=reverse("admin:shop_payout_change", args=[payout.pk]))
"""

from .models import Kind, Level
from .services import mark_read, notify, recent, unread_count

__all__ = ["Kind", "Level", "mark_read", "notify", "recent", "unread_count"]
