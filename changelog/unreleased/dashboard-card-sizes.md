## Added
- Each person sizes the cards of their dashboard: in edit mode a card's size menu sets its width (Small, Medium,
  Large, Full width: 2, 3, 4 or 6 of the 6 columns) and its height (1, 2 or 3 rows of 300 px), and so do the grips
  on its right and bottom edges, dragged. The size is kept in the person's own layout; a taller card's chart stretches
  to its height.

## Upgrade notes
- A dashboard layout (`DashboardLayout.layout`) can now hold `{"slug": ..., "span": ..., "rows": ...}` for a card its
  person resized, next to plain slugs. Code of your own that reads the field reads it through
  `ui.dashboard.layouts.stored()` (the slugs) and `layouts.sizes()` instead. `register_widget()` takes `span` 4 and 6
  too (two thirds, the whole row), and `rows` (1, 2 or 3; default 1).
