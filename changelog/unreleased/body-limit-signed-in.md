## Security
- One signed-in account can no longer hold every signed place of a process (`BodyLimitMiddleware`): the signed pool
  has a share per account, `account_signed_readers` (default 2, below `signed_readers` 3), as well as per address.
  A view-only account that trickled three bodies from two addresses used to refuse every other signed-in save,
  action, import and sign-in of that process with 503. A person whose own uploads hold their account's share is told
  to try again once the other upload has finished.
- Under gunicorn, a signed-in body also gets a deadline: `anonymous_seconds` plus its declared length at
  `signed_bytes_per_second` (default 32 KB/s, about 330 seconds for the largest 10 MB body). It is a budget per
  declared length, not a check on progress. The robust fix stays on the host: a reverse proxy that buffers whole
  bodies (nginx `proxy_request_buffering on`, `client_body_timeout`), or an ASGI server.

## Upgrade notes
- `SUPERAPP_BODY_LIMITS` takes `signed_bytes_per_second` and `places["account_signed_readers"]`. With the default
  share of 2, a third upload from the same account while two are still arriving gets 503, saying to try again once
  the other upload has finished. A project that lowers `signed_readers` keeps `account_signed_readers` below it.
