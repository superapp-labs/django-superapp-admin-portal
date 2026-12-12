## Added
- Centred lists, opt-in per person: an app puts `el-lists-centred` on `<html>` (`ui.layers.register_html_class`,
  returning `layers.LISTS_CENTRED` for the people it chooses, from its `ready`), and their lists, and the table
  skeleton while one loads, sit in the same centred box as the overview and settings instead of the whole window: for
  people whose lists are a few short rows (a partner's portal). Full width (Settings > Appearance) still wins; staff's
  lists are unchanged. `register_html_class` puts any class on `<html>` from the first paint without drawing a layer.
