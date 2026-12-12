## Security
- The editor, its review, Duplicate, a status wizard and a record's history ask permission before they look for the
  record: someone who may not use such records gets 403 for one that exists and for one that doesn't alike. Before,
  a missing record answered "doesn't exist" and an existing one 403, which told whether a record existed. The history
  no longer reads the record's events before Django refuses the person.
