## Changed
- A section's dialog (a record page module's pencil, `?_fieldset=`) says "Save" / "Cancel" instead of "Update": it
  saves a part of the record where it is. The drawer's whole form still says "Update <name>". "Save" is Django's own
  translatable string, so it is translated wherever Django's admin is.
