## Changed
- A dashboard widget with nothing to show draws, faded in the border greys, the chart it would have had (a line for a
  chart, a number over a line for a metric, three rows for a list) with its words in a pill over it, instead of a
  dashed box. Its words are still `empty_text` (or what a callable `empty_text(data)` says of its data). A widget
  chooses another drawing with `register_widget(..., placeholder="bar")` (line, area, bar, meter, donut, metric,
  list); `components.charts.ChartPlaceholder(kind)` draws one anywhere. A test that looked for the dashed box's CSS
  (`.el-wcard-empty` with a dashed border, `padding: 16px`) now finds `.el-wcard-empty > .el-wcard-pill`.
