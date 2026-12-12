## Changed
- A drawer or dialog opens at its form's final size, over a skeleton shaped like the form instead of a spinner: the
  locked strip, each section's heading, a closed section's line, each row of fields as tall as its widget (a two-box
  selector, a rich-text editor and a text area as tall as theirs), the primary button's place; a confirmation's title
  and text. The form replaces it in place, and a dialog opens at the height the same form last took in this tab (any
  record's). A form coming back with its errors grows in a 180 ms transition (none with reduced motion). The record
  page's pencils, Edit, Delete and Archive, a list's Add and a related list's add give their form's skeleton
  (`data-ui-rows`; `containers.opens(rows=)`, `containers.form_rows()`, the heights in `containers.SKELETON_PX`).
  Only the form's shape is kept (sessionStorage, at most 60 forms), never what was typed.

## Fixed
- Django's two-box selector (`filter_horizontal`) fits a 496 px dialog: its panels share the width instead of
  overflowing sideways.
