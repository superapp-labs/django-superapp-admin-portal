## Upgrade notes
- A TextField of a `SuperAppModelAdmin` is unfold's plain textarea unless its admin opts it in to the rich-text
  editor, so a TextField that showed the editor now shows a textarea, with the HTML the editor saved as markup. Opt in
  each field that should keep rich text, on its admin or inline: `rich_text_fields = ("body",)`; or every TextField of
  one admin: `formfield_overrides = {**SuperAppModelAdmin.formfield_overrides, models.TextField: {"widget":
  RichTextWidget}}` (`from superapp.apps.admin_portal.widgets import RichTextWidget`). This includes components'
  TextFields edited in admin-portal, such as the email component's `Contact.notes`, WhatsApp message bodies and
  error-tracking notes.
