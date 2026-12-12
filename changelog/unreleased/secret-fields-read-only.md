## Security
- A field in an admin's `secret_fields` shows as "••••••••" (or "-" when empty) in every read-only display. That
  covers the record page, the form of someone who may only view the record (Unfold's page and the drawer's locked
  strip), and a secret that is also in `readonly_fields`. Those used to show the stored value in plain text, and a
  secret email address showed in plain text on the record page even to people who may change it. Only the form of
  someone who may change the field holds the value, in its masked input. List columns, `ui_details` and export
  resources are the admin's own: keep secrets out of them.
