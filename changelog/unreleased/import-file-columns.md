## Security
- An import never sets a FileField or ImageField, with django-import-export's default resource or a project's own:
  those columns are read-only, and the import's column list and template leave them out. A cell used to become the
  stored file's name unchecked, so someone who may add and change one model could point a row at another record's
  file, get its link (a signed one, on private storage), and have django-cleanup delete that file once the row
  changed again. Exports keep the names.

## Upgrade notes
- Imports no longer set file fields: a file column in an import file is ignored. A project that imported stored file
  names on purpose sets them another way, such as a data migration or a management command that checks each name.
