## Security
- The admin's autocomplete (`portal/autocomplete/`, with a ChainedForeignKey's declared filters) is now the admin
  site's own view, behind `admin_view` like every admin page: only active, signed-in staff reach it, and its answers
  are never cached. It used to be a separate route ahead of the admin's. A signed-in person who wasn't staff, but held
  view permission on a model, could list that model's records by name and probe its search fields.

## Upgrade notes
- The `smart-select-autocomplete` URL name is gone. Reverse `admin:autocomplete` instead, at the same address.
