## Upgrade notes
- A dashboard layout (`DashboardLayout.layout`) can now hold `{"slug": ..., "span": ...}` for a card its person
  resized, next to plain slugs. Code of your own that reads the field reads it through
  `ui.dashboard.layouts.stored()` (the slugs) and `layouts.sizes()` instead. `register_widget(span=...)` also takes 4
  and 6 (two thirds, the whole row).
