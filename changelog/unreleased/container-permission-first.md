## Fixed
- Add, edit, delete and archive in a container ask permission first: someone who may not gets Django's own 403
  before the record's form or inlines are built (to choose between the container and a page) and before the
  record's relations are read; an admin with `ui_edit_in_page` no longer sends them to the page first.
- Archive answers 403 for a record the person may not change and for one that isn't there alike (it said 404 for a
  missing one, so its answer told whether a record existed).
