## Changed
- A drawer or dialog opens at about its form's final size, over a skeleton shaped like the form (its rows of fields
  and the primary button's place) instead of a spinner, and the form replaces it in place. A dialog opens at the
  height the same form last took in this tab (any record's), and a form coming back with its errors grows in a
  180 ms transition (none with reduced motion). The record page's pencils, Edit and a related list's "Add" say how
  many rows their form has (`data-ui-rows`; `containers.opens(rows=)`, `containers.form_rows()`), for the first
  open. Only the form's shape is kept (sessionStorage, at most 60 forms), never what was typed.
