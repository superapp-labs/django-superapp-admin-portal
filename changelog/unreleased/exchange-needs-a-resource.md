## Security
- An admin imports and exports only through a resource it names (`resource_classes`, or its own
  `get_resource_classes`, `get_import_resource_classes` or `get_export_resource_classes`). Without one there is no
  Import or Export, and their pages answer 403. django-import-export's fallback, a resource of every model field,
  ignored the admin's exclude, fieldsets and read-only fields. Someone who may add and change invoices could import
  a finalised invoice as paid with a new total, and someone who may only view users could export every user's
  password hash from an admin whose form leaves it out.
- Each imported row is validated by its model (`full_clean`: field validators and the model's `clean()`), as the
  admin's form validates it. django-import-export skips this unless a resource sets `clean_model_instances`, so a
  value the database didn't check, such as a text longer than its field, was stored.

## Upgrade notes
- An admin that names no resource loses its Import and Export. To keep them, give it a resource that lists exactly
  the fields its readers may see and its importers may set (`resource_classes = [CustomerResource]`; the showcase's
  are in example/superapp/apps/showcase/resources.py), and scope the resource's `get_queryset` where an import must
  not reach every row.
- Imports now refuse rows the model's validation refuses. A resource that must skip it sets
  `clean_model_instances = False` in its Meta.
