## Added
- Settings › Profile is now **Personal details**, Stripe's page of that name: stacked sections, each with its actions
  on its title's row, label / value rows, compact tables with a "…" menu per row, and edits in the dialog. Other apps
  add sections to it from their `AppConfig.ready()` (`settings_groups/profile.py`: `ProfileSection`,
  `register_profile_section`), with an order, a permission and a visibility of their own, actions, rows, a table, a
  note and a form the portal edits in its dialog or on the page. The authentication component adds sign-in,
  connected accounts, passkeys, two-step authentication and sessions this way.
- A container's form can post as a page (`leaves=True` on `ui/containers/frame.html`), for a flow that goes on
  elsewhere, such as another app's confirmation of who is asking.

## Upgrade notes
- The language moved from Settings › Appearance to Settings › Personal details ("Auto-detect" follows the browser;
  no Language section when the project has one language). Appearance's apply URL still takes `language`; a template of your own that posted it with Appearance's no-script
  form saves it on Personal details instead (`admin:settings_profile_edit` with the key `language`).
- The name on Personal details is edited in the dialog (`admin:settings_profile_edit` with the key `user`); the page
  still saves a POST of `first_name` and `last_name` made to it, but answers an htmx request for `section-name` with
  the whole page (the section's id is `section-user` now).
