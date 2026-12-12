## Changed
- A record page is a step wider: a 1440 px content box (1280 before; the `--record-max: 1520px` token counts the
  gutters), so its main column and its rail both have room; the skeleton shown while one loads is as wide. The
  overview and settings stay at 1280 px (`--page-max`), lists fill the window, and Full width (Settings >
  Appearance) still makes every page as wide as a list. Windows under 1600 px look as before (a record fills the
  space up to about 1760). The Unfold theme keeps its single 1440 px width (`--record-max` equals its `--page-max`).
