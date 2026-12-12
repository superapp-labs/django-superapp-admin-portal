## Changed
- A record page shows "Recent activity" and "Events" in the right column, under the rail, on wide screens, and after
  the main column on narrow ones; their "+ Add note" is a "+" there.

## Upgrade notes
- An admin that wants "Recent activity" and "Events" at the end of the main column again sets
  `ui_activity_aside = False`. An admin with `ui_activity_first = True` (a payment's "Timeline") keeps it first in
  the main column.
