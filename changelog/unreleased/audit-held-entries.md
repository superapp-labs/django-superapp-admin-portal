## Security
- A denied or failed audit entry outlives the rollback of the request that recorded it. Recorded inside the
  request's transaction, it is now written when the request ends (`AuditContextMiddleware`), so a refused import,
  export or action stays on the trail and in the forwarding outbox with `ATOMIC_REQUESTS` on, and a submit-line
  action that raises keeps its failed entry (the admin's change form is always atomic). Both used to roll back with
  the request. Successful entries still share the caller's transaction.

## Upgrade notes
- `record()` with a denied or failed result inside a web request's transaction returns the event before it is saved
  (no `pk` until the request ends). Code that needs its `pk` at once records it outside the transaction.
