## Changed
- Settings › Personal details reads as Stripe's page: one **User** section (Name, the sign-in name when it isn't the
  email, Password with an (i) and Email, read only, no line under the title) with one "Edit" on its title row; its
  dialog has the name fields and, under them, the ways to change the rest ("Change in account settings" with account
  pages, or another app's "Change password" and "Change email"). The separate Sign-in section is gone. Stripe's
  measures: titles 20/28 bold, 32 px between sections, rows 60 px apart in a list 800 px wide with a 188 px label
  (14/20 500), title-row buttons 28 high with a 12 px icon, a 240 px language select (DESIGN_SYSTEM.md §15).

## Added
- `extend_profile_section(key, rows=..., actions=..., permission=...)` (`settings_groups/profile.py`): an app adds
  rows and title-row actions to another app's section; a row whose `key` the section has (`ProfileRow.key`: User's
  `name`, `username`, `password`, `email`) takes its place, the others come after. A section edited in the dialog
  shows its rows' actions in that dialog, under its fields.
- `ProfileSection.expand(request)`: a section that stands for several, one per thing the person has (a connected
  account each), each with its own key. `ProfileSection.image_sources(request)`: the https origins of the pictures a
  section shows, which only Personal details' Content Security Policy then allows (img-src, never scripts).
- A section's table may sort by a column: `ProfileColumn(label, sort=...)`, each row's `sort_values`, the table's
  `sorted_by`; the header links to `?<section key>-sort=<key>` (`-<key>` descending).

## Upgrade notes
- The portal's `sign-in` section is gone: its rows are User's (`password`, `email`, `username`). An app that
  registered `sign-in` to replace them keeps a section of that key; to put its rows into User instead, call
  `extend_profile_section("user", rows=...)` with rows keyed `password` and `email`.
- The User section's dialog is titled "Edit user" (it was "Edit name").
