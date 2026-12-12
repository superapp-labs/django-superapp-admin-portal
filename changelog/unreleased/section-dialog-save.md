## Changed
- A section's dialog (a record page module's pencil, `?_fieldset=`) and a field's own dialog (a rail value's "Edit
  ✎") say "Save" / "Cancel" instead of "Update": they save a part of the record where it is (Metadata's said "Save"
  already). The drawer's whole form still says "Update <name>". "Save" is Django's own
  translatable string, so it is translated wherever Django's admin is.
