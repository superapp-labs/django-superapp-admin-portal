## Fixed
- Once Personal details' "Edit name" saves, the sidebar's account shows the new name, and its initial, at once. It
  used to keep the old name until the next page.

## Upgrade notes
- A profile section of your own whose save changes something outside it names those parts by id in `also_refresh`
  (the portal's User section: `ACCOUNT_ID`, the sidebar's account); the page loads them again with the section.
