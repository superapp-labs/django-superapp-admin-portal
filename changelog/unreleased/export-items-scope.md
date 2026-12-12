## Security
- An "export selected" POST (`export_items`) accepts only rows of that export, the list's rows with the admin's
  `get_queryset` scoping. A row the person can't see is now refused like a missing one. django-import-export checked
  each posted value against every key in the table, so about a thousand values from a view-only user scanned the
  whole table a thousand times.
