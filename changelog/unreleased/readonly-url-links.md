## Security
- A read-only URLField value is a link only when Django's URLValidator accepts it (http, https, ftp, ftps), as
  Django's own admin does. Unfold linked any value, so a stored `javascript:` URL, which an import can save because
  it skips the form, became a clickable link for view-only users and for fields in `readonly_fields`, on the record
  page, its inline rows, the edit drawer, the summary rail and the editor. Any other value now shows as text.
