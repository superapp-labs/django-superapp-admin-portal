## Fixed
- A section's dialog (`?_fieldset=`) of an admin with `prepopulated_fields` (a slug filled from a title) no longer
  fails when the section holds the field without its sources, or the sources without the field: it keeps only the
  entries whose field and sources it holds. The whole form keeps them all.
