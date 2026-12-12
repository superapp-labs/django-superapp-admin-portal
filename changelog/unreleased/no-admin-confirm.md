## Security
- SuperAppModelAdmin no longer mixes in django-admin-confirm's `AdminConfirmMixin`, and the portal no longer installs
  it. No admin turned its confirmation on. Yet any Save that carried `_confirmation_received` took the record and
  file staged under cache keys every user shares and saved them, before the admin's permission checks and outside
  the change view's transaction. On an admin with `confirm_add` or `confirm_change` and a file field, someone who may
  only add could put their file on another row, and django-cleanup then deleted that row's own file. Someone with no
  permission could also save another person's unconfirmed change.

## Upgrade notes
- django-admin-confirm is no longer a requirement, and `admin_confirm` is gone from the settings the portal adds.
  `confirm_add` and `confirm_change` on a SuperAppModelAdmin no longer ask before a Save. A project that needs the
  confirmation page installs django-admin-confirm and adds `AdminConfirmMixin` to that admin itself. In version 1.3.1
  its confirmation of a file field saves before the admin's permission checks.
