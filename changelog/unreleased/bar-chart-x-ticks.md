## Added
- `BarChart(x_ticks=...)`: the categories that get an x label, as indexes (`x_ticks=(0, 10, 20, 29)`) or with their
  own text (`x_ticks={0: "00", 12: "12", 23: "23"}`). They show at every width (the middle labels are otherwise hidden
  under 420 px), the first and last inside the plot's edges; the tooltip keeps the category's own name. For a chart
  in a narrow column.
