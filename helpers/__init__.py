"""Older import paths, kept for projects that use them: SuperAppModelAdmin (now admin/) and BaseModel (models/).
Importing this package also installs the read-only field that renders custom_html_field values (readonly_field.py)."""

from ..admin import SuperAppModelAdmin
from ..models import SuperAppBaseModel as BaseModel
from .readonly_field import SuperAppAdminReadonlyField

__all__ = ["BaseModel", "SuperAppAdminReadonlyField", "SuperAppModelAdmin"]
