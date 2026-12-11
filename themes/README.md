# Themes

How the admin's look is chosen and built. Open it to pick a theme for a project, to change one, or to add one.

## Choosing

Set it once in the project's settings; nobody switches it at runtime:

```python
SUPERAPP_THEME = "dashboard"        # "dashboard" (default) or "unfold"; "stripe", its former name, still works
SUPERAPP_THEME_ACCENT = "#0072E9"   # optional: your brand colour instead of the theme's
```

People still choose light, dark or system mode, density and motion for themselves (the account menu). An unknown
theme or a malformed colour is a system check error (`admin_portal.E201`, `E202`); the former name `"stripe"` is a
warning (`admin_portal.W201`) and means `"dashboard"` until a later version drops it.

| Theme | Look | Rules for writing pages |
|---|---|---|
| `dashboard` | slate greys (zinc in dark mode), a cobalt accent, system font ([design system](dashboard/DESIGN_SYSTEM.md), its colours and contrast in §2) | [dashboard/CLAUDE.md](dashboard/CLAUDE.md) |
| `unfold` | django-unfold's defaults: gray, purple, Inter ([design system](unfold/DESIGN_SYSTEM.md)) | [unfold/CLAUDE.md](unfold/CLAUDE.md) |

## How it works

- A theme is **tokens only**: `themes/<name>/tokens.css` sets every colour, font, size, radius, shadow, layout
  measure and duration the components use, for light and dark, under `:root[data-theme="<name>"]`. Every template
  and component is shared, so pages look right in every theme without knowing which one is on.
- `frontend/entry.css` imports every theme's tokens into the one stylesheet (`static/admin_portal/theme/ui.css`);
  `frontend/css/tokens.css` gives them their Tailwind names (`bg-bg-sub`, `text-text-3`, `rounded-card`, ...).
- The page skeleton writes `data-theme` from `SUPERAPP_THEME` and preloads only that theme's fonts
  (`Theme.font_preloads`). A brand colour adds `data-accent` and the tokens [colors.py](colors.py) derives from it,
  each checked against WCAG contrast.
- unfold's own markup reads `--color-base-*` / `--color-primary-*`: the dashboard theme sets them through
  `UNFOLD["COLORS"]` (ui/tokens.py), other themes in their tokens.css.

## Adding a theme

1. `themes/<name>/__init__.py` with `THEME = Theme(name=..., label=..., description=..., accent=...)`, and register
   it in `THEMES` (`themes/__init__.py`).
2. `themes/<name>/tokens.css`: copy `dashboard/tokens.css`, keep every name, set every value in the light block and
   again in the `.dark` block. A token left out falls back to the dashboard theme's value.
3. Import it in `frontend/entry.css` after the others; run `frontend/dist.sh` and commit the build.
4. `DESIGN_SYSTEM.md` (what differs) and `CLAUDE.md` (the rules for writing pages) next to it.
