## Upgrade notes
- `manage.py check` fails (admin_portal.E005) when an admin's or inline's `rich_text_fields` names something that
  isn't a field of its model, or isn't a list or tuple: fix the name.
