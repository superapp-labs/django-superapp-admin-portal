## Added
- A dashboard widget's `empty_text` may be a callable of its data, for a card whose reason for having nothing to
  show can differ ("Not reported" / "Not counted yet"); words still work, and "" keeps "No data". It is checked when
  the widget is registered (it must take the data as its one argument), and the template gets the words as
  `empty_text` (`Widget.empty_words`).

## Fixed
- A long empty-card reason wraps centred inside the dashed box instead of running into its edge.
