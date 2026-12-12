## Upgrade notes
- Changing Settings › Mail's server, port or encryption removes the saved relay password unless the same save sets a
  new one: type the password again under Sign-in after moving the relay. A settings group of your own can do the same
  for its secrets with `secret_destinations` (settings_groups/models/settings_group.py).
