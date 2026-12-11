"""The admin portal's models: the base model projects build on (base.py), and the models of the audit trail
(audit/models.py), the notifications (notifications/models.py) and the admin theme (ui/models.py), which belong to
this app."""

from ..audit.models import AuditEvent, AuditOutbox
from ..notifications.models import Notification, NotificationPreference
from ..ui.models import ColumnChoice, ExchangeUpload, SavedView, UserPreference
from .base import SuperAppBaseModel

__all__ = [
    "AuditEvent",
    "AuditOutbox",
    "ColumnChoice",
    "ExchangeUpload",
    "Notification",
    "NotificationPreference",
    "SavedView",
    "SuperAppBaseModel",
    "UserPreference",
]
