## Changed
- Editing a record opens in its drawer or dialog even when the form's widgets bring scripts (a rich-text editor, a
  select2 picker, Django's two-box selector of `filter_horizontal` and its calendar): their scripts and stylesheets
  load once before the form shows. It used to open as a page. An admin's form has "Open as page" beside ×.

## Fixed
- Django's two-box selector (`filter_horizontal`, `filter_vertical`) no longer gets a stray "Choose…" button beside
  it.

## Upgrade notes
- A widget whose script sets itself up only as the page loads (on `DOMContentLoaded`, or `load`) stays plain in a
  drawer. Make the script also set up what is inside `event.target` on Django's `formset:added` event, as Django's,
  Unfold's and admin-portal's widget scripts do, or keep that admin's edits on pages with `ui_edit_in_page = True`.
