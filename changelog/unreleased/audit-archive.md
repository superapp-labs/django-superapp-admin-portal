## Security
- Archive and Unarchive (`ui_archive_field`, user deactivation by `is_active` included) write an audit entry: one
  `<app>.<model>.change` per archive or unarchive, by the person who did it, with "Archived." or "Unarchived." as its
  summary. A change message given as words, not Django's list, used to count as a save that changed nothing, so these
  changes reached only Django's own log (mutable, not forwarded, deleted with the person's account).
