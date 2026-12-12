## Added
- A record page can open with its next step right under the header, across the page, before the key facts:
  `UIDetailMixin.ui_next_step_first = True` (a step to take before anything else, such as a review). Off by default:
  the step still opens the main column.
- `NextStep(progress=..., percent=...)`: one step of several says how far along it is, in words ("3 of 5 stations
  checked", translated by the caller) and a bar at `percent` (0-100), a `progressbar` to screen readers named by the
  step's title. Words alone without a percent.
