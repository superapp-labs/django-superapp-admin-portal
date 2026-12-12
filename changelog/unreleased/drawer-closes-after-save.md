## Fixed
- A drawer opened from a list (Edit on a row) stays closed once its form is saved, and Back afterwards doesn't open
  it again. The list loaded again from an address that still had the drawer in it (`?drawer=`), so the drawer
  opened again over the saved list.
