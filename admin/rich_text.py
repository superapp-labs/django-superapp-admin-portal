"""Rich text, field by field: the admin names the TextFields that edit in the rich-text editor."""

from typing import Any

from ..widgets import RichTextWidget


class RichTextFieldsMixin:
    """Edits the TextFields named in ``rich_text_fields`` in the rich-text editor (widgets/rich_text.py); every other
    TextField stays unfold's plain textarea. SuperAppModelAdmin and the inlines (admin/inlines.py) have it::

        class ArticleAdmin(SuperAppModelAdmin):
            rich_text_fields = ("body",)

        class NewsletterAdmin(SuperAppModelAdmin):  # every TextField of the admin
            formfield_overrides = {**SuperAppModelAdmin.formfield_overrides, models.TextField: {"widget": RichTextWidget}}

    A named field stores the HTML Trix writes. The editor wins over ``formfield_overrides``; a widget given to the field
    itself (a form's ``Meta.widgets``, a secret field's) wins over the editor."""

    rich_text_fields: tuple[str, ...] = ()

    def formfield_for_dbfield(self, db_field: Any, request: Any, **kwargs: Any) -> Any:
        if db_field.name in self.rich_text_fields and "widget" not in kwargs:
            kwargs["widget"] = RichTextWidget
        return super().formfield_for_dbfield(db_field, request, **kwargs)  # type: ignore[misc]
