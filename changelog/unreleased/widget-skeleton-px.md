## Added
- A form widget of a project's own can say how tall it is while a drawer or dialog loads: `skeleton_px`, a class
  attribute or a property, in px under its label line, an int or a (wide, phone) pair (a list of boxes with hints,
  a logo row, a number with a box under it). The skeleton then has the form's real height on the first open; before,
  such a widget counted as one 32 px box and the dialog grew when the form came. A value that isn't px (negative,
  over 2000, not a number, a property that fails) is logged and the widget's kind's height used.
