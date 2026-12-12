## Fixed
- A record whose primary key is 0 opens like any other: its page and its list row's "…" menu no longer fail when
  the admin has Unfold actions (`actions_detail`, `actions_row`), and those actions check their permissions on the
  record. In the document editor, its saved line items show as saved ("Save", "Remove item") and stay in the
  preview while unchanged; so do the line items of a model whose key is set before it is saved (a UUID).
