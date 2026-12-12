## Security
- Import and export are held to what each person may do in the admin, on every admin. That applies to a resource
  the admin names and to django-import-export's resource of every model field, which used to ignore the admin's
  exclude, fieldsets and read-only fields. Someone who could add and change invoices could import a finalised
  invoice as paid with a new total, and someone who could only view users could export every user's password hash
  from an admin whose form left it out.
  - An export has the list's rows and only the fields the person sees in the admin: the record page's fields, its
    read-only fields, the list's columns and the key.
  - Neither ever reads or writes a hidden field, whoever asks and whatever resource is used: an excluded field, a
    secret the admin or the model names (`secret_fields`, e.g. a settings group's), a user's password, or a field
    the admin's forms show as a password or a secret.
  - An import checks each row. A row it updates must be one of the admin's rows for that person and needs their
    change permission for it. A new row needs their add permission, and a row the resource deletes their delete
    permission.
  - A row sets only the fields of the person's form for that row (the add form, or the change form made for that
    record) that the form lets them set: shown, not read-only and not disabled. So a record's own read-only fields
    hold, such as a paid invoice's status and memo, and so do the fields its form's `__init__` disables or removes
    for that record. Each value is cleaned by that form, then by the model; a many-to-many column is set only when
    its field is enabled in that form.
  - A column the person sees but may not set on that row is refused when its value differs from the row's; the
    same value passes, so an export imports back. A column the import doesn't take, such as an excluded field or a
    secret, is ignored and named in the preview.
  - A row that breaks one of these is listed with its problem and is never written.
- Each imported row is validated by its model (`full_clean`: field validators and the model's `clean()`), as the
  admin's form validates it. django-import-export skips this unless a resource sets `clean_model_instances`, so a
  value the database didn't check, such as a text longer than its field, was stored.

## Upgrade notes
- An export leaves out the fields a person doesn't see in that admin: those outside its fieldsets, read-only fields
  and list columns, and the hidden ones (excluded fields, the admin's or the model's `secret_fields`, a user's
  password, fields shown as a password or a secret). A named resource's own columns that are no model field,
  such as a method or a related record's value, stay.
- An import now needs the admin's add or change permission (it used to need both), and each row then needs the
  permission it uses. A row that sets a field the person's form for it doesn't set, or names a key they may not
  change, is refused. Leave the key empty to add a row.
- Imports refuse rows the model's validation refuses. A resource that must skip it sets
  `clean_model_instances = False` in its Meta.
