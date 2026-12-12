## Changed
- A record page's Delete check (why a record can't be deleted, an archivable record "in use") asks one EXISTS per
  relation that could say so instead of running Django's delete collector, which read every related row on each
  view (ui/deletion.py). The answer is the collector's: PROTECT and RESTRICT past any CASCADE, a multi-table
  child's parent rows, many-to-many links, a project's own on_delete; where a lookup can't follow the rows (a tree
  of records of one model, a GenericRelation leading to a PROTECT) the collector still answers. Deleting still
  collects everything, as Django does.
- An archivable record counts records of its own model that would be deleted with it (a subcategory) as "in use",
  and no longer counts its own parent row (multi-table inheritance), which made such a record never deletable.
