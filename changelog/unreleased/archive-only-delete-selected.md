## Security
- On an archivable admin (`ui_archive_field`), "Delete selected" also refuses a record that other records use. It can
  only be archived, as the record's own Delete already said. The rule now sits in `get_deleted_objects`, the hook
  Django's delete view and "Delete selected" share. "Delete selected" used to delete such a record anyway, and
  Django deleted the records that depend on it along with it, such as a product's prices.
- Not covered yet: deleting such a record as an inline row of another record's form. Django's inline formset checks
  only protected records there. No admin of the portal or the showcase edits an archivable model as an inline.
