## Fixed
- An autocomplete (select2, an admin's `autocomplete_fields`) in a drawer, a dialog or a form page shows one focus
  ring: its search box no longer draws a second rounded box with its own ring round the caret, among the chips or at
  the top of the dropdown. Its box is drawn as every input (the ring, the focus ring and halo, the red ring of an
  invalid field, the grey of a disabled one); before, an invalid autocomplete showed no red at all.
- Unfold's file input no longer shows a second ring inside its box, and the two-box selector's lists no longer draw a
  ring inside their panels: the panel's border shows the focus and an invalid field.
- The "×" on an autocomplete's chips sits in the chip's middle, not at its top.
