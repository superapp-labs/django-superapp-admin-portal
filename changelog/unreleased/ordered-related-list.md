## Added
- An ordered list on a record page: a `ui_related` entry with `"order_field"` (an integer, float or decimal field of
  the related model) lists every related row in that order and lets whoever may change those records drag a row by
  its handle (mouse, touch, pen) or move it with the arrow keys, then "Save order": one POST numbers the record's rows
  1, 2, 3 … again in a transaction, the rows locked, only this record's rows the related admin's queryset shows; the
  record's history and audit trail name the rows that moved. "Add <thing>" under the rows opens the related add form
  in a dialog with the record locked; the new row goes last without asking its place, and a link row's picker leaves
  out what the record has already when the pair is unique. `"remove": True` adds a box per row and "Remove", which
  asks "Remove 2 stations?" and deletes those related rows through the related admin, never the records they link
  to. A link row's first cell opens the record it links (the station); its "…" is filled when it opens, so a few
  hundred rows stay light. ui/related_lists.py documents it; the showcase's collections use it.
- manage.py check names a `ui_related` entry that is no reverse relation (admin_portal.E301) or whose `order_field`
  is no number field of the related model (admin_portal.E302).

## Upgrade notes
- Run collectstatic: ui.js and ui.css changed.
- To make a related table an ordered list, add `"order_field": "<field>"` (and `"remove": True` for removal) to its
  `ui_related` entry. The related model's admin must be a SuperAppModelAdmin on the same site (its add form, its
  permissions and its queryset are used); its foreign key to the record must be a ForeignKey. Rows with the same
  number keep their key order until the first "Save order" numbers them 1, 2, 3 ….
- In an add form opened with a locked record (`?<foreign key>=<pk>`), a second foreign key that is unique together
  with it no longer offers the records already linked to that record.
- manage.py check now stops at a `ui_related` entry that names no reverse relation of the model (admin_portal.E301):
  such a record page failed when it opened.
