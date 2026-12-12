## Security
- The portal no longer mounts django-mass-edit's mass-change page (`portal/<app>/<model>-masschange/<ids>/`). Its
  action was off and no admin used it, yet any staff user could open it by URL. It checked the model's change
  permission once and built one form from the first row for every row, so a draft listed first let someone with
  change permission rewrite a paid invoice's fields, which InvoiceAdmin keeps read-only, and the save wrote no audit
  event.

## Upgrade notes
- django-mass-edit is no longer a requirement, and `massadmin` and the `MASSEDIT` setting are gone from the settings
  the portal adds. A project that used its mass-change page or `MassEditMixin` installs it, lists `massadmin` in
  `INSTALLED_APPS` and mounts `massadmin.urls` itself, knowing that the page skips the admin's per-row permissions,
  read-only fields and audit trail.
