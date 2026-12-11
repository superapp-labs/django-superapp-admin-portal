## Upgrade notes
- Only a superuser changes Settings › Mail and sends its test mail: whoever sets the relay or the sender address
  receives every mail of the project, password-reset links and sign-in codes included. Staff who hold
  `superapp_settings.change_mailsettings` without being superusers (for example through a role's `*.change_*`) now
  see the page read only. An approval handler (`SUPERAPP_SETTINGS_CHANGES`) can't delegate it: their save is refused
  before it reaches the handler.
