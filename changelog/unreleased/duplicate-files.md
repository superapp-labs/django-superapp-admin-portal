## Security
- Duplicate leaves files with the original: the copy and its copied line items start without them. They used to
  name the original's stored files, so clearing or changing a file on the copy made django-cleanup delete a file the
  original still names.

## Upgrade notes
- A record copied with Duplicate no longer carries the original's files: upload them on the copy if it needs them.
