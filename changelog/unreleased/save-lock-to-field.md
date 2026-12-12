## Security
- A Save locks the record's row before reading it however the request names the record. The change form, the delete
  view and the editor skipped the lock when the request carried a `_to_field`, which Django always accepts for the
  primary key: a Save with `_to_field=id` read the row unlocked and wrote it back whole, undoing a payment or a
  finalisation that committed meanwhile, and the editor then didn't ask `get_editor_disabled_reason` again.
  `lock_row()` takes the field the record is named by.
