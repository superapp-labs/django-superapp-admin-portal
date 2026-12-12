## Security
- One signed-in account can no longer hold every signed place of a process (`BodyLimitMiddleware`): the signed pool
  has a share per account, `account_signed_readers` (default 1), as well as per address. A view-only account that
  trickled three bodies from two addresses used to refuse every other signed-in save, action, import and sign-in of
  that process with 503.
- Under gunicorn, a signed-in body also gets a deadline: `anonymous_seconds` plus its declared length at
  `signed_bytes_per_second` (default 32 KB/s, about 330 seconds for the largest 10 MB body). It is a budget per
  declared length, not a check on progress. The robust fix stays on the host: a reverse proxy that buffers whole
  bodies (nginx `proxy_request_buffering on`, `client_body_timeout`), or an ASGI server.

## Upgrade notes
- `SUPERAPP_BODY_LIMITS` takes `signed_bytes_per_second` and `places["account_signed_readers"]`. With the default
  share of 1, a second upload from the same account while its first is still arriving gets 503 (try again).
