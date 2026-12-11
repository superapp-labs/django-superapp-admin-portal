## Security
- An inline's "Copy as CSV" (`display_copy_action`) puts no spreadsheet formula on the clipboard: text that starts
  with `=`, `+`, `-`, `@`, a tab or a carriage return and is no plain number gets a leading `'`, the rule every
  export already follows, and a tab inside a value becomes a space instead of starting a cell of its own. "Paste"
  takes that `'` back, so a copied value pastes back unchanged.

## Removed
- `static/admin_portal/js/tabular_inlie_import_export.js`, the misspelled copy deprecated in v0.0.30. It had the same
  flaw.

## Upgrade notes
- A `Media` or template that still loads `admin_portal/js/tabular_inlie_import_export.js` loads
  `admin_portal/js/tabular_inline_import_export.js` instead (`SuperAppTabularInline` already does).
