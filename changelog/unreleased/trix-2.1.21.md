## Security
- Rich-text fields (`RichTextWidget`, opted in per field with `rich_text_fields`) run on Trix 2.1.21, vendored in
  `static/admin_portal/vendor/trix/`, never on the Trix 2.1.1 that django-unfold 0.111 and 0.112 still ship. 2.1.1 is
  open to eight published XSS advisories, the last ones fixed in 2.1.18: GHSA-qm2q-9f3q-2vcv, GHSA-6vx4-v2jw-qwqh,
  GHSA-j386-3444-qgwg, GHSA-mcrw-746g-9q8h, GHSA-g9jg-w8vm-g96v (stored XSS through `data-trix-attachment`),
  GHSA-qmpg-8xg6-ph5q, GHSA-53p3-c7vp-4mcc and GHSA-53g2-mvcc-q9x3 (attribute injection from pasted HTML). Unfold's
  toolbar, template and `trix.config.js` stay; its Trix no longer loads.

## Upgrade notes
- An admin or form that sets unfold's `WysiwygWidget` itself still loads unfold's Trix 2.1.1: give it
  `superapp.apps.admin_portal.widgets.RichTextWidget` instead.
- Run collectstatic: Trix's files are new (`static/admin_portal/vendor/trix/`), and the theme's ui.css and ui.js
  changed.
