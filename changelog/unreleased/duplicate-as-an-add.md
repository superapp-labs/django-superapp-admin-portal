## Security
- Duplicate's default (`ui_duplicate` without a `duplicate_object` of the admin's own) makes the copy as the person's
  add page would, as Django's "Save as new" does. It copies only the fields their add form sets, so read-only and
  excluded fields take their defaults. Line items are copied only for an inline they may add to, with that inline
  form's fields. Someone who may add and view, but not change, used to duplicate a paid record into a new one that
  was still paid.

## Upgrade notes
- On an admin with `ui_duplicate` and the default `duplicate_object`, a copy no longer takes the original's read-only
  or excluded fields, or the line items of an inline the person can only view. An admin that wants more copied, or
  state set on the copy, overrides `duplicate_object`.
