# Django SuperApp - Admin Portal
[CHANGELOG.md](CHANGELOG.md) lists the changes of every version and the upgrade steps to do by hand after `copier update`.

Requires Python 3.13, Django 6.0 and django-unfold 0.111 (exact versions in `requirements.txt`).

### What you get

The theme's screenshots (lists, records, drawers, dialogs, the gallery, settings) come from the example project's
showcase (`example/`, a sample business). The first ones come from another demo project: its API connections,
Inventory and Organizations entries are its own apps, and the Audit trail sidebar link is added as shown under "Audit
trail" below.

![Search palette](docs/screenshots/search-palette.png)
**Search palette** (Cmd/Ctrl+K): finds sidebar pages, "New …" for the models you may add, and list actions.

![Audit trail](docs/screenshots/audit-trail.png)
**Audit trail**: who changed, ran or signed in to what, when and from where; tabs, filters, search and CSV export.

![Secret and markdown widgets](docs/screenshots/secret-and-markdown-widgets.png)
**Widgets**: `secret_fields` stay masked (reveal and copy buttons while editing); `MarkdownEditorWidget` edits text with a preview.

![Settings](docs/screenshots/settings-saved.png)
**Settings**: an index of cards, a page per app's settings group (changed by users with the permission and recorded in the audit trail), and everyone's personal settings.

![Error page](docs/screenshots/error-page.png)
**Error pages**: 400 to 503 and CSRF failures in the admin's look, with a way back and no technical details.

![Admin home, dark theme](docs/screenshots/admin-home-dark.png)
**Sidebar and themes**: each app adds its own sidebar group; unfold's light, dark and system themes.

### Where things are

Each building block is a package with one module per class or concern; the package re-exports them, so imports
such as `from superapp.apps.admin_portal.widgets import SecretInput` or the dotted path
`superapp.apps.admin_portal.errors.csrf_failure` work as they always did.

| Package | What is in it |
|---|---|
| `admin/` | `SuperAppModelAdmin` (`model_admin.py`) and the inlines (`inlines.py`) |
| `models/` | `SuperAppBaseModel` (`base.py`); the audit trail's and the theme's models are exported from here too |
| `forms/`, `widgets/`, `decorators/`, `db_fields/` | the login form; the chained select, Markdown editor and secret inputs; `custom_html_field`; `ChainedForeignKey` |
| `autocomplete/`, `middleware/`, `checks/`, `errors/` | relation autocomplete; the request cache; the system checks; the error pages |
| `helpers/` | older import paths (`SuperAppModelAdmin`, `BaseModel`) kept for projects that use them |
| `ui/` | the admin theme: its admin mixins, pages, views and shell |
| `notifications/` | the bell, its panel and the Notifications page; `notify()` for other apps (see "Notifications") |
| `settings_groups/` | the Settings pages: the index, a page per settings group, personal settings (see "Settings") |
| `themes/` | the themes: the templates, template overrides, CSS and JS they share in `themes/base/`, each theme's tokens and own files in `themes/<name>/` (see "Themes") |

### Getting Started
1. Create the project with `django_superapp bootstrap-project` (run `django_superapp docs` to download the latest best practices).
2. Setup `admin_portal` app using the below instructions:
```bash
cd my_superapp;
cd superapp/apps;
django_superapp bootstrap-app \
    --template-repo https://github.com/django-superapp/django-superapp-admin-portal ./admin_portal;
cd ../../;
```
3. `make migrate`: the app ships its migrations (`superapp.yml`: `migrations: shipped`); don't generate any for it in
the project.

### Documentation
Run `django_superapp docs` to download the latest best practices.

### Site name

Set `SUPERAPP_SITE_NAME = _("My Project")` in the project's `superapp/settings.py` (before
`extend_superapp_settings` runs) to name the admin. It defaults to "SuperApp", so the component file stays unedited.
A site name set in Settings > General (below) wins over it.

### Themes

`SUPERAPP_THEME` is the import path of the admin's theme, in the project's settings (`extend_superapp_settings`
writes the default there: `"superapp.apps.admin_portal.themes.dashboard.THEME"`, slate greys, zinc in dark mode, a
cobalt accent). The built-in themes can also be named `"dashboard"` or `"unfold"` (django-unfold's own look);
`"stripe"`, the dashboard theme's former name, still works and is reported by a system check warning
(`admin_portal.W201`). A theme can live in one of the project's own mini apps: it builds on a built-in theme and
changes only its tokens, templates, stylesheets or scripts, and `SUPERAPP_THEME` names it by its path
([themes/README.md "A theme in your own mini app"](themes/README.md#a-theme-in-your-own-mini-app)). Optionally
`SUPERAPP_THEME_ACCENT = "#RRGGBB"` sets your brand colour instead of the theme's. Each theme's design system and
the rules for writing pages in it are in [themes/README.md](themes/README.md).

A project changes one of the admin's templates by putting a file of the same name in its own templates folder
(`superapp/templates/`, in `TEMPLATES`' `DIRS`): it wins over every theme's copy, and template names don't depend on
where the admin keeps its files. Where they are and the order they are looked up in: [themes/README.md
"Folders"](themes/README.md#folders).

### Admin theme

Every admin gets a new look on top of unfold: a sidebar and top bar with the search palette, lists with tabs, a
filter sheet and a row menu, read-only record pages, adding and editing in a drawer over the page (sections and
confirmations in small dialogs), toasts, and Roboto with inline SVG icons (Lucide's). It is unfold underneath: the
same `ModelAdmin` options, actions, filters, inlines and widgets work, and nothing has to change in a project's admins.

![Payments list](docs/screenshots/theme-list.png)
**Lists**, as Stripe's: saved views as tabs (the person's own ones too: "+ Save as"), one "Filter" button whose
popover filters by each `list_filter` field and applied filters as pills, instant search, Table settings (columns,
their order, wrapped cells, rows per page), sortable columns, "Edit" and a "…" menu per row (Open, the admin's row
actions, Copy ID, History, Delete), a dark bar while rows are ticked, "Viewing 1–20 of 844 results" with Previous /
Next, and cards on a phone.

![Record page](docs/screenshots/theme-record.png)
**Record pages**: read-only, the way Stripe shows a payment or a customer: the status by the title, key facts with
copy buttons under it and the actions on the right; each fieldset is a module with a pencil (that fieldset's form in
a dialog), inlines and related records are compact tables, "Recent activity" has notes and what happened, and a rail
on the right lists the record's details. See "Record pages" below.

![Add drawer](docs/screenshots/theme-add-drawer.png)
**Adding**: "Add …" opens the add form in a drawer from the right; once saved, the new record's page opens.

![Edit drawer](docs/screenshots/theme-edit-drawer.png)
**Editing**: "Edit" opens the whole form in the drawer, read-only fields as a locked strip, rarely needed sections
collapsed, an inline's rows as summary rows whose own form swaps in (Back / Next). After "Update" the page shows the
change. See "Drawers and dialogs" below.

![Section dialog](docs/screenshots/theme-section-dialog.png)
**One section**: a module's pencil edits that fieldset alone in a dialog.

![Dark theme](docs/screenshots/theme-list-dark.png)
**Light, dark and system** themes, picked in the account menu at the bottom of the sidebar.

![Component gallery](docs/screenshots/theme-gallery.png)
**Component gallery** (`admin:ui_gallery`, `/<admin>/ui/gallery/`): every component with sample data, for building
pages of your own (also the column chooser, the structured input, the diff view and the date formats below).

**Which page an admin gets.** An admin keeps unfold's own list, record or add page where the theme's could lose
something it set up: a template of its own (`change_list_template`, `change_form_template`, `add_form_template`),
a sortable list or inline (`ordering_field`), horizontal filters, `conditional_fields`, or an `add_view` of its own.
An admin can also say it: `ui_list = False`, `ui_detail = False`, `ui_add_dialog = False` (or `True` to insist).
More per-admin options (`ui_summary`, `ui_empty_text`, `ui_status_column`, `ui_row_menu`, `ui_row_edit`,
`ui_per_page_choices`, `ui_count_cache`, `ui_add_fields`, `ui_quick_look`, cards with `ui_card_templates`, the rail's
`get_ui_details`, ...) are listed in the docstrings of `ui/admin.py`; the list's views and filters are below, the drawer's in "Drawers and dialogs".

**Views and filters on a list.** Saved views are tabs above the search; "All" first, then the admin's, then each
person's own (`admin_portal.SavedView`: "+ Save as" keeps the search and filters shown, "⋯" renames, deletes, and
the tabs drag into another order). The admin's are plain lookups or a condition in Python:

```python
class PaymentAdmin(SuperAppModelAdmin):
    list_filter = ("created", "amount", "status", "customer")  # bare names: the theme's filters
    ui_views = (
        (_("All"), {}),
        (_("Succeeded"), {"status__exact": "succeeded"}),
        (_("Disputed"), {"status__exact": "disputed"}, {"key": "disputed", "more": True}),  # under "⋯"
    )
    ui_quick_filters = (QuickFilter("recent", _("Recent"), q=recent_q),)  # a tab of a condition in Python
    ui_view_counts = False  # True: count cards with each view's count (a review queue) instead of tabs
    ui_export_date_field = "created"  # the export's date range (default: the first date filter)
    ui_section = (_("Transactions"), ("shop.payment", "shop.payout"))  # lists as tabs under one title (each admin)
```

"Filter" opens a popover with each `list_filter` field: dates (in the last N days, equal, between, on or after,
before or on), numbers (equal, between, greater, less), choices and Yes / No as boxes, foreign keys as a search of
the related admin's records (its `search_fields`, queryset and view permission; names only for records the person may
view), text (contains, is equal to). Each writes plain Django lookups into the address (`?status__in=a,b`,
`?created__date__gte=2026-12-05`), which Django's ChangeList applies as usual, so a link, Back and a saved view all
work. A bare field name and Django's own Date / Choices / Boolean / Related filters get the theme's
(`ui.filters.DateFilter`, `NumberFilter`, `ChoicesFilter`, `BooleanFilter`, `TextFilter`, `RelatedFilter`, usable
in `list_filter` as `("created", DateFilter)`); any other filter shows its own links or inputs in the popover.
`ui_filters = False` keeps Django's filters for one admin. A link that names only a view (`?view=failed`) opens it.

### Drawers and dialogs

Adding and editing happen in a container over the page, the way Stripe's dashboard does it (`ui/containers.py`;
the look and the rules: [DESIGN_SYSTEM.md](themes/dashboard/DESIGN_SYSTEM.md) §8 Form):

- **Drawer** (from the right, full height, 673 px): "Add customer" from the list and "Edit customer" (the whole
  form, `<change url>?_edit=1`). After adding, the new record's page opens; after editing, the drawer closes and the
  page shows the change. The drawer is in the address (`?drawer=<path>`): a reload or a shared link reopens it, Back
  closes it.
- **Dialog** (centred, 496 px; 368 px for a confirmation): one fieldset (`<change url>?_fieldset=<slug of its
  title>`, "Edit billing information"), a record added from a picker ("+ Add “Jane”": the related admin's add form,
  pre-filled from what was typed, then selected), deleting ("Delete customer Ava Patel?", what goes with it) and
  archiving.
- Esc, ✕, the scrim or Back on a changed form ask before anything is lost; `⌘↵` saves. On a phone the drawer is a
  full-screen sheet and the dialog a bottom sheet.

Saving stays the admin's own: the add and change views, `save_model` / `save_related`, permissions, history and the
audit trail, as on Django's pages. Without JavaScript (or in a new tab) every link opens the same form as a page. A
form whose widgets need scripts of their own opens as a page too; dates and times use the browser's own fields so
they don't.

| Option | On | What it does |
|---|---|---|
| `ui_add_container` | the admin | Where "Add …" opens: `"drawer"` (default), `"dialog"` (a form of a few fields) or `"page"`. |
| `ui_archive_field` | the admin | A field that archives instead of deleting (`"active"`, `"is_active"`, `"archived_at"`): adds Archive / Unarchive (`<app>_<model>_archive`); a record other records use can then only be archived. |
| `ui_archive_text` | the admin | What archiving hides, one sentence for its dialog ("Archived products can't be sold."). |
| `ui_native_dates` | the admin | `False` keeps Django's calendar widgets (the form then opens as a page). |
| `ui_summary_fields` | an inline | What a row shows in the drawer: field names, a tuple for values on one line (`(("amount", "currency"), "interval")`). Default: the first two fields. |
| `ui_inline_table` | an inline | `True`: an editable table instead of summary rows (rows of a few short fields). |

Fieldsets are the form's sections; `classes=("collapse",)` makes one a closed "<Name> ▾" disclosure. A parent's "+"
link to `<add url>?<field>=<pk>` locks that field to the parent.

A page or view of your own opens in the same containers: give a link `data-ui-drawer` or `data-ui-dialog`
(`data-ui-size="sm"`; `opens("dialog", "sm")` gives the attributes), answer the request that carries
`X-UI-Container` with the frame (`{% component "ui/containers/frame.html" with title=… action=… submit=… %}`, the
body inside) and the form's post with `saved()` (the page re-renders what changed), `created(obj)`, `go(url)` or
the form again (`invalid(response)`, 422).

#### Record pages

A record's page (`UIDetailMixin`, on every `SuperAppModelAdmin`; DESIGN_SYSTEM.md §8 "Detail") shows the record
and changes nothing itself: "Edit <name>" (and the "Details" pencil) opens the whole form in the drawer
(`?_edit=1`), a module's pencil opens its fieldset in a dialog (`?_fieldset=<slug of its title>`), "+" on a related
table opens the related add form with this record filled in (`?<fk>=<pk>`). Those are Django's own add and change
views (ui/containers.py), so validation, permissions, `save_model`, the history and the audit trail work as before;
after a save the page loads its content again. Without JavaScript each is a page.

- **Breadcrumbs** (`ui/crumbs.py`, one component in every header): a record shows its list's section title
  (`ui_section`: "Transactions") or the list's name, a link back to the list with the person's filters; with
  `ui_parent = "product"` (a foreign key) the parent's trail instead ("Products › Pro plan" above a price); its
  history, delete and edit pages, the editor, wizards and pages of your own add the record
  (`crumbs.within(model_admin, request, obj)`; `crumbs.trail(model_admin, request)` for the add page). A crumb to a
  page the person may not open is words alone. `get_ui_breadcrumbs(request, obj)` replaces a record's trail
  (`obj` None: the add page). Lists and other top-level pages have none.
- **Header**: the list as breadcrumb, the record's name with its status badge (the list's status column, or
  `get_ui_detail_badges`), one line of key facts (`get_ui_detail_facts`: `DetailRow`s, `copy=True` adds a copy
  button; default the ID), and the actions (below). `get_ui_key_facts` adds a strip of 3-5 facts under it.
- **Main column**: a module per fieldset (label over value, "—" for nothing), each inline and each relation in
  `ui_related` as a table of five rows with "N results" (the related list filtered by this record) and "+", then
  "Recent activity" and "Events" (the admin's history). `ui_activity_first = True` puts the activity first (a
  payment); `ui_activity = False` leaves both out.
- **Rail**: the newest pinned note, "Insights" (`get_ui_insights`), "Details" (the ID, `get_ui_details`,
  timestamps, related records; `ui_details_shown` rows before "Show more"), more sections
  (`get_ui_detail_sections`: a payment's "Customer"), the fieldsets with `"classes": ("ui-aside",)`, and
  "Metadata". A `DetailRow` can carry a small `icon` and an `edit` link: `edit=self.ui_field_edit_url(request,
  obj, "description")` puts "Edit ✎" after the value, that one field in a dialog (the admin's form for it; only
  where the field is shown, not read-only, and the record theirs to change).
- **The record header's touches**: the breadcrumbs over the title (below); the uppercase eyebrow, the model's
  icon and name ("PAYMENT"), is opt-in (`ui_eyebrow = True`, `ui_eyebrow_icon`); header buttons without key chips (the shortcut is in the tooltip); `ui_edit_action = "menu"`
  puts "Edit <name>" in "More actions" (False: nowhere) for records changed by their actions and one-field
  dialogs; `ui_activity_title = _("Timeline")`; `ui_events = False` folds the edits into the timeline; a fieldset
  with `"classes": ("ui-form-only",)` is in the edit form only; a breakdown module from `get_ui_cards`
  (`ui.record.breakdown_card(title, [BreakdownRow(label, value, info=, children=, total=)])`).
- **On a phone** the rail comes first, the key facts are a grey band of rows, and the actions sit in a bar at the
  bottom of the screen (the first one wide, "…" for the rest).

```python
class CustomerAdmin(SuperAppModelAdmin):
    ui_related = (
        "subscriptions",  # the related admin's list columns
        ("payments", {"columns": ("amount_cell", "status_badge", "created"), "title": _("Payments")}),
    )
    ui_notes = True              # "+ Add note" in Recent activity, the pinned note in the rail
    ui_metadata_field = "metadata"  # a JSONField of keys and values, with its own dialog

    def get_ui_detail_facts(self, request, obj):
        return [DetailRow(_("Email"), obj.email, copy=True)]

    def get_ui_insights(self, request, obj):
        return [DetailRow(_("Total spend"), format_money(obj.total_spend, obj.currency, code=True))]
```

**Related tables** read through the related admin: its `get_queryset(request)` filtered by the record (so its
tenants, soft deletes and per-person scoping apply), its list columns and `list_select_related`, its
`has_view_permission` per row; the count is of that same queryset. A relation whose admin the person may not view
isn't shown. An inline's table shows only for whoever may view the inline.

**Metadata** shows only when the page shows that field to the person; its pencil and dialog only where the field
isn't read-only for them and they may change the record. The dialog saves through the admin's own form for that
field (`get_form(request, obj, fields=[name])`), `save_model` and `log_change`.

**Notes** (`ui_notes = True`; the `admin_portal.Note` table, run `manage.py migrate`): whoever may change the record
writes them (`**bold**`, `_italic_`, Cmd/Ctrl+Enter to add, Esc to cancel); the newest pinned one sits in the rail
as a yellow card. A note is deleted by its author or with `admin_portal.delete_note`.

**Actions** (`get_object_actions(request, obj)`, a list of `ui.record_actions.ObjectAction`): up to three buttons,
the primary first; the rest in "More actions" (grouped by `group`, destructive last). The default list is the
admin's Unfold detail actions, "Edit <name>" (`E`), Duplicate (`ui_duplicate`), Archive / Unarchive
(`ui_archive_field`), "View history" and "Delete <name>" (disabled, saying why, while other records keep it). Make
it follow the record's state:

```python
from superapp.apps.admin_portal.ui.record_actions import ObjectAction

def get_object_actions(self, request, obj):
    actions = []
    if obj.can_refund:
        actions.append(ObjectAction(_("Refund payment"), refund_url, container="dialog", icon="undo", shortcut="R"))
    elif obj.status == "disputed":
        actions.append(ObjectAction(_("Refund payment"), "", disabled_reason=_("Everything was refunded already.")))
    return actions + super().get_object_actions(request, obj)
```

`container` is where it opens: `"drawer"`, `"dialog"` (`size="sm"` for a confirmation), `"page"` or `"post"` (a
button that POSTs with the CSRF token); `kind` is `"primary"`, `"secondary"` or `"danger"`. A list row's "…" menu
is made of the same actions: `{% load ui_record %}{% object_actions_menu obj %}`.

**An action's own dialog**: a view of the admin (`get_urls`) that answers with
`ui.record_views.dialog_response(request, context)` (the container frame, 422 with the errors; a page without
JavaScript; context: `title`, `form`, `url`, `submit`, `notice`, `danger`, `cancel`) and, once saved,
`record_views.saved_response(model_admin, request, obj, toast=_("Payment refunded"))` (the container closes and the
page shows the change; the toast only when it was opened from a list row). The showcase's payment refund and cancel
are examples (`example/superapp/apps/showcase/admin/payment.py`).

**Recent activity** (`get_ui_timeline(request, obj)`, a list of `ui.timeline.TimelineEntry`; default
`ui.timeline.timeline()`): the notes, the record's audit events (an event's `details["summary"]` shows under its
title, see "Audit trail"), its creation, and one entry per save (the audit entry and Django's `LogEntry` of the same
save become one). Names are shown only to holders of `admin_portal.view_auditevent`. Dates have a dotted underline:
hovering or focusing one shows it in the project's time zone, in UTC and on the person's computer
(`{% load ui_record %}{% ui_time value %}`).

**Pages of your own.** Subclass `ui.views.UIPage` (or `UIFormPage`, `UIModelPage`), set `title`, `template_name`
and `permission` (`None`: every user the admin lets in; `"app.codename"` or a list: Django permissions; or a
callable), and add it with `ui_page(MyPage, "my-page/", "my_page")` in `extend_superapp_admin_urlpatterns`. The
templates use the components in `themes/base/templates/ui/components/` (`{% component "ui/components/callout.html"
... %}`); the gallery shows each one. A fragment that sets its own `ETag` and `Cache-Control: private, max-age=…` (a
dashboard's chart loaded with htmx) needs `ui_page(..., cacheable=True)`; otherwise the admin answers `never_cache`.

**Settings** (all optional; set them in the project's `superapp/settings.py` or the environment it reads):

| Setting | Default | What it does |
|---|---|---|
| `SUPERAPP_IMPORT_MAX_ROWS` | `5000` | Rows an import file may have. |
| `SUPERAPP_IMPORT_MAX_BYTES` | `5242880` (5 MB) | The largest file an import takes. |
| `SUPERAPP_IMPORT_MAX_UNPACKED_BYTES` | `52428800` (50 MB) | What an Excel file (a zip) may unpack to. |
| `SUPERAPP_IMPORT_UPLOAD_LIFETIME` | `86400` (a day) | Seconds an uploaded import file waits for Confirm before it is removed. |
| `IMPORT_EXPORT_TMP_STORAGE_CLASS` | unset (the database) | django-import-export's setting: where an import file waits for Confirm. |
| `IMPORT_FORMATS` / `EXPORT_FORMATS` / `IMPORT_EXPORT_FORMATS` | unset (CSV, Excel, JSON, YAML) | django-import-export's settings: the formats offered (bounded while read). |
| `IMPORT_EXPORT_IMPORT_PERMISSION_CODE` / `_EXPORT_PERMISSION_CODE` | unset | django-import-export's settings: a model permission import or export needs on top of add and change, or view. |
| `SUPERAPP_UI_CACHE` | `"default"` | The cache the shell keeps sidebar counts in. |
| `SUPERAPP_HELP_URL` | unset | Where the top bar's help button goes (the project's docs); without it, an `admin:help` page if there is one, else no button. |
| `SUPERAPP_SITE_URL` | unset | The address people open the project at (`https://admin.example.com`, no path), for `web_url()` (see "Absolute links"). Only needed once code builds such a link. |
| `FORMAT_MODULE_PATH` | `["superapp.apps.admin_portal.ui.formats"]` | Django's own setting, set only when the project hasn't: the date formats below. `None` keeps Django's. |

**How projects get the CSS.** The stylesheet (`static/admin_portal/theme/ui.css`) is compiled from unfold's own Tailwind
source plus the themes' stylesheets (`themes/`, built by `frontend/`), so every class unfold's templates and Python use
exists, as in unfold's shipped file; the scripts, htmx, Alpine and the fonts are built files too. They ship with the
component: a project needs no Node to run it. Tailwind classes that only a project's own templates use (and unfold
doesn't) need the project's build: default-project's `ui-assets` Docker stage runs `frontend/build.sh --scan superapp
--css-only` and writes `superapp/static/admin_portal/theme/ui.css` (`make ui-css` runs it by hand; `make start-docker`
runs it before collectstatic). A changed file under `frontend/` or a theme's `templates/`, `template_overrides/`, `css/`
or `js/` (`themes/`) of this component needs `frontend/dist.sh` (Docker only) and the rebuilt files committed;
`tests/test_ui_assets.py` fails on a stale build.

**Alpine without eval and the Content Security Policy.** Every admin page runs htmx 2 and Alpine's CSP build,
which evaluates no code: its expressions are parsed (one expression per attribute, no globals). With neither
`SECURE_CSP` nor `SECURE_CSP_REPORT_ONLY` set, admin_portal enforces `strict_csp()` (`SECURE_CSP`): scripts only from
the site or with the request's nonce, no inline handlers, no `'unsafe-eval'`, styles inline allowed (unfold writes
`style=""`). A project's own policy is left as it is (default-project sets the same one itself).

What unfold wrote for Alpine's standard build is rewritten for the CSP build, so unfold's own pages work too:

- `themes/base/js/csp.js` registers unfold's components as Alpine data (`theme`, `searchCommand`, `unfoldArrayWidget`),
  puts unfold's `sortRecords` / `moveRecords` on the page's root data (sortable lists and inlines,
  `ordering_field`), and adds directives and magics for what templates wrote inline (`x-select-model`,
  `$goKeepingHash`, `$here`, `$do`, ...: the list is at its top);
- `themes/base/template_overrides/` overrides the unfold templates whose expressions it can't run: the change form's
  action, the horizontal filters (an inline `oninput`), unfold.contrib.forms' `ArrayWidget`,
  unfold.contrib.simple_history's history rows, conditional fields (`unfold/helpers/fieldset_row.html` with
  `ui_changeform_condition`) and the page links (`ui_paginator_number`). Each says what it changes; keep them in step
  when unfold is upgraded (`ui/lint/unfold_pins.py` fails when unfold changes one of them). Form widgets render through
  the project's templates (`FORM_RENDERER = "django.forms.renderers.TemplatesSetting"`, set when the project has none),
  so the widget overrides apply too.

The build checks it (`frontend/lint/alpine_csp.mjs`, run by `build.sh`): every Alpine expression in the scanned
templates, in unfold's templates and in those of the unfold.contrib apps admin_portal installs (the ones overridden
here excepted) is parsed with the CSP build's own parser, and inline handlers, `javascript:` URLs and inline
`<script>` blocks without the nonce are refused. One it finds fails the build: the component's (`frontend/dist.sh`)
and a project's (default-project's `ui-assets` stage scans every app's templates). Write an inline script as a
static file (data through `json_script` or `data-` attributes) or give it `nonce="{{ csp_nonce }}"`; Unfold's
`conditional_fields` expressions must be ones the CSP build can parse (comparisons, `&&`, `||`, no globals).

**Everything from the project's own static files.** No page loads anything from another host (no CDN, no font
service), so a project runs without internet access and the policy names no other host: `'self'` (plus the
project's own static file bucket) for scripts, styles, fonts and images, on every page, GraphiQL and the API docs
included. Third-party browser files sit in the component's static folder at exact versions, listed in `vendor.json`
(npm package, version, the file in its tarball, licence, SHA-256); `python3 utils/vendor.py check` verifies them (the tests
run it) and `python3 utils/vendor.py refresh` downloads the pinned versions again from the npm registry, checks each
tarball against the registry's integrity hash and records the new SHA-256:

| File | Package | Licence |
|---|---|---|
| `js/apex.min.js` | apexcharts 3.48.0 | MIT |
| `vendor/easymde/easymde.min.{js,css}` | easymde 2.20.0 | MIT |
| `vendor/font-awesome/` (CSS, woff2) | font-awesome 4.7.0 | OFL-1.1 and MIT |
| `theme/vendor/htmx.min.js` | htmx.org 2.0.11 | 0BSD |
| `theme/vendor/alpine.min.js` | @alpinejs/csp 3.17.6 | MIT |
| `theme/fonts/*.woff2` | @fontsource/roboto, roboto-mono 5.3.1 | OFL-1.1 |

The icons are drawn inline, not shipped as files: their shapes in `ui/icons.py` are Lucide's (lucide-static 1.89.0,
ISC, the Feather-derived ones also MIT), with the licence in `ui/icons_LICENSE.txt` (DESIGN_SYSTEM.md §4 "Icons").

`manage.py check` reports a template or static stylesheet of any installed app that loads a script, stylesheet,
font or image from another host (`admin_portal.E003`, `utils/offline_assets.py`; links people click are fine), and
`tests/test_offline_assets.py` fails on it: vendor such a file into the app's static folder instead.

### Your preferences

![Account menu](docs/screenshots/theme-account-menu.png)

The account menu at the bottom of the sidebar saves the person's theme (Light, Dark, System) and language on the
server (`admin_portal.UserPreference`, one row per person; blank means not chosen), so they follow the person to every
browser. Settings > Appearance (`admin:settings_appearance`, see "Settings") changes the same values, plus density,
motion and page width (Centred, the default: a record, the overview and settings in a centred 1280 px box as
Stripe's; or Full width, as wide as a list); the keyboard shortcuts drawer its `shortcuts` switch (`on` / `off`, see "Top bar and keys"). The buttons post to `admin:ui_preferences` (`/<admin>/ui/preferences/`, POST, signed in); a value it doesn't
know is refused (400) and nothing is saved.

`LanguagePreferenceMiddleware` makes a signed-in person's saved language win over the browser's. admin_portal's
settings insert it after Django's `LocaleMiddleware` and after `AuthenticationMiddleware` (it reads `request.user`;
Django's own order puts the locale first), whatever order the apps' settings run in; without `LocaleMiddleware` it is
not added (nothing would apply a language per request). A project that sets `MIDDLEWARE` after the apps ran adds
`superapp.apps.admin_portal.ui.preferences.LanguagePreferenceMiddleware` there itself; `manage.py check` warns when it
is missing (`admin_portal.W104`) or before either of them (`admin_portal.W105`). Run `manage.py migrate` after
updating.

### Columns

![Column chooser](docs/screenshots/theme-columns.png)

Every admin list lets each person choose its columns, saved per person and list (`admin_portal.ColumnChoice`). On
the theme's list it is "Table settings" (the sliders icon by the search): a box per column that applies at once, the
columns dragged into another order (or Alt + ↑ / ↓), "Wrap cells", rows per page and "Reset to default"; on unfold's
list (including django-import-export's, which draws its list inside it) "Columns" next to the search. The first column
(it opens the record), the `list_display_links` and `list_editable` columns and columns without a heading always
stay.

```python
class OrderAdmin(SuperAppModelAdmin):
    list_display = ("number", "customer", "status", "total", "created_by", "updated_at")
    default_hidden_columns = ("created_by", "updated_at")  # hidden until the person chooses
```

An admin with a `change_list_template` of its own keeps that template and shows every column; set `ui_columns = True`
when that template includes `ui/portal/columns.html` (it needs `column_choice` and `columns_field` from the context,
which the admin passes). `ui_columns = False` turns the chooser off for one admin. Saving needs the list's view
permission, and only names of the admin's own columns are stored.

### Structured input

![Structured input](docs/screenshots/theme-structured-input.png)

`StructuredInput` edits a list or a small JSON object row by row. The field stays a textarea (what the form submits,
and what shows without JavaScript); the theme's script builds the editor next to it and writes every change back, so
the server validates exactly what it did before. "Form / JSON" (or "Form / Text") shows the text.

```python
from superapp.apps.admin_portal.ui.structured_input import StructuredInput

class ShippingForm(forms.ModelForm):
    class Meta:
        widgets = {
            "copies_to": StructuredInput(kind="list", value_format="lines"),  # one item per line
            "tags": StructuredInput(kind="list"),                             # a JSON array
            "surcharges": StructuredInput(kind="map"),                        # a JSON object of names and values
            "extra": StructuredInput(kind="json"),                            # any JSON, checked as you type
        }
```

`value_format` is `"json"` (default), `"lines"` or `"comma"` (lists only); `options={"multiline": True}` gives list
items small text areas. The widget brings no script of its own (the editor is in the theme's `ui.js`) and puts its
data in an attribute, so it works inside edit cards and the add dialog, which htmx swaps in, under the strict CSP.

### Diff view

![Diff view](docs/screenshots/theme-diff.png)
![Diff view, dark](docs/screenshots/theme-diff-dark.png)

`ui/diffs.py` and `ui/components/diff.html` show what changed between two versions: a summary, a list that jumps to
each entry, and a card per entry with a unified and a side-by-side diff (remembered in the browser), line numbers,
the changed words marked, unchanged lines folded and large files collapsed.

```python
from superapp.apps.admin_portal.ui import diffs

view = diffs.build([
    diffs.Change("config/billing.toml", old_text, new_text),
    diffs.Change("customer", json.dumps(before), json.dumps(after), kind=diffs.FIELDS, title="Customer C-10992"),
    diffs.Change("payment_api_key", old_key, new_key, secret=True),  # only "changed", never a value
])
```
```django
{% include "ui/components/diff.html" with view=view %}
```

`kind=diffs.FIELDS` compares two JSON objects key by key (a record's fields, a settings object) with the JSON diff one
click away. Entries that didn't change are left out. Every text is escaped in Python, and the work is bounded: a file
over `MAX_FILE_BYTES` (256 KB) or `MAX_FILE_LINES` (4000), or past the page's `PAGE_LINE_BUDGET` (20000 lines), shows
as "too large to compare here". The script (folding, the side-by-side switch) is in the theme's bundle; without it
everything is shown.

### Document editor

Records that are documents with an output (an invoice and its PDF and email) are created and edited on a
full-page focus editor with a live preview, then reviewed in a dialog before they go out, as Stripe's invoice editor
(`ui/editor.py`; the showcase's invoices use every part):

```python
class InvoiceAdmin(SuperAppModelAdmin):
    ui_editor = "document"
    ui_editor_key_field = "customer"   # the rest waits for it
    ui_editor_autosave = True          # the key field creates a draft; each change saves it
    ui_editor_fieldsets = (
        (_("Customer"), {"fields": ("customer",)}),
        (_("Items"), {"fields": (), "classes": ("ui-lines",)}),   # where the line items go
        (_("Additional options"), {"fields": ("memo", "footer")}),
    )
    ui_duplicate = True
    inlines = [InvoiceLineInline]      # ui_line_fields = ("description", "quantity", "unit_amount")

    def get_preview_tabs(self, request, obj):
        return [PreviewTab("pdf", _("PDF"), "showcase/invoice/preview_pdf.html")]

    def get_review_options(self, request, obj):
        return [ReviewOption("finalize", _("Finalise only"), _("Finalise")),
                ReviewOption("send", _("Finalise and send"), _("Finalise and send"))]

    def review_document(self, request, obj, mode, data):
        invoices.finalize(obj.pk, send=mode == "send", request=request)
```

- "Add" (`add/`) and `<pk>/edit/` are the editor: a 68 px top bar (✕, the title, "Draft saved at 14:20", "Hide
  preview", the primary "Review invoice"), the form in a centred column and the preview (one server template per
  tab, in an iframe, drawn again from the form ~500 ms after each change, nothing saved). The change URL stays the
  record's page; ✕ goes there. It is the admin's own change form underneath: validation, permissions, `save_model`
  / `save_related`, the history, the audit trail and `ui_seen` work as on every page.
- Without autosave the editor asks before leaving with changes (the unsaved-changes guard).
- Every link that asks for the record's form ("Edit <name>" `?_edit=1`, a section's pencil `?_fieldset=`) opens the
  editor while `get_editor_disabled_reason` allows; a field the address fills in (`add/?customer=12`, a customer's
  "+" invoices) starts chosen and stays a choice; a related module's "+" for a document opens the editor as a page.
- An inline with `ui_line_fields = (title, quantity, price)` becomes line items: summary rows, "Find or add an item"
  (`get_editor_catalogue(request, query)` → `CatalogueItem(label, hint, values)`), a sub-form in place with the live
  sum ("€1,200.00 × 1 = €1,200.00") while the rest fades.
- Review (`<pk>/review/`): a 944 px dialog, the options as a segmented choice, the preview beside it; the primary's
  words follow the choice (`?mode=send` starts on one: a draft's "Send invoice"); `review_document` does the work,
  then the record's page. Sending is a choice, never the default.
- Duplicate (`<pk>/duplicate/`, POST): `duplicate_object` (default: the fields and the line items), then the copy's
  editor; the record's "Duplicate" action says "Duplicating…" meanwhile.

| Option | Default | What it does |
|---|---|---|
| `ui_editor` | `None` | `"document"`: add and edit on the editor. |
| `ui_editor_key_field` | `None` | The field everything after waits for (dimmed, inert) until it has a value. |
| `ui_editor_autosave` | `False` | The key field creates the record as a draft and every committed change saves it. |
| `ui_editor_fieldsets` | the admin's fieldsets without `ui-aside` ones | The editor's sections; a `ui-lines` fieldset with no fields holds the line items. |
| `ui_editor_add_title` / `ui_editor_change_title` | "Create <name>" / "Edit <name>" | The top bar's title. |
| `ui_editor_submit_label` | "Review <name>" ("Save <name>" without review options) | The primary's words. |
| `ui_editor_edit_label` | the record's "Edit <name>" | The record action that opens the editor while `get_editor_disabled_reason` allows. |
| `ui_editor_currency_field` | `"currency"` | The field the line items' sums take their currency from. |
| `ui_editor_template` | `"ui/editor/editor.html"` | The editor's page. |
| `ui_review_form` | a `mode` choice of the options | The review dialog's form (a `mode` field and the options' own fields). |
| `ui_duplicate` | `False` | Offers "Duplicate <name>" (`<app>_<model>_duplicate`). |

Hooks: `get_preview_tabs`, `get_preview_context(request, obj, lines)`, `get_editor_catalogue`,
`get_editor_disabled_reason(request, obj)` (why a record stays off the editor, e.g. a finalised invoice),
`format_line_amount`, `get_review_options`, `get_review_title`, `review_document`, `duplicate_object`. A preview
template extends `ui/editor/document.html` and draws with the `el-doc-*` classes (DESIGN_SYSTEM.md §8).

### Status wizards

A change of status with consequences (mark an invoice paid, void it) is asked step by step in the drawer, each step
one Django form, a summary column on the last ("Status: Open → Paid", "Unpaid balance €0.00") (`ui/wizard.py`):

```python
class InvoiceStatusWizard(Wizard):
    eyebrow = _("Change invoice status")

    def steps(self, answers):            # the path so far; it may branch on earlier answers
        path = [Step("mark", _("Mark invoice as"), MarkStatusForm)]
        if answered(answers, "mark", "status") == "void":
            path.append(Step("void", _("Mark invoice as void"), NoteForm, summary=True,
                             notice=_("Voiding is permanent.")))
        return path

    def summary(self, answers): ...      # {"title", "from", "to", "rows", "events"}
    def done(self, answers): ...         # the change itself, in one transaction

class InvoiceAdmin(SuperAppModelAdmin):
    ui_wizards = {"status": InvoiceStatusWizard}

    def get_object_actions(self, request, obj):
        actions = super().get_object_actions(request, obj)
        return [*actions, self.wizard_action(request, obj, "status", _("Void invoice"),
                                             group=_("Change invoice status"), answers={"mark__status": "void"})]
```

`<pk>/wizard/<name>/` answers a container frame: 385 px, 730 px with the summary; "Change invoice status · Step 2
of 3"; Cancel on the first step, then Back, Next, and Confirm on the last. Earlier answers travel as hidden fields
and are checked again on Confirm; `?<step>-<field>=value` answers a step in advance (the record's "Void invoice"
opens at the void step). A step with errors comes back with them (422); a `ValidationError` from `done` shows above
the form; Confirm closes the drawer and the record page shows the change (`containers.saved()`). Opened directly it
is a page. Only whoever may change the record may use it, and only while `disabled_reason()` says nothing.

| Option | Default | What it does |
|---|---|---|
| `ui_wizards` | `{}` | The admin's wizards by name: `{"status": InvoiceStatusWizard}` (`<app>_<model>_wizard`). |

### Import and export

![Import dialog](docs/screenshots/theme-import-dialog.png)
**Step 1**: the file (the format is picked from its name), a template file per format and what goes in each column.

![Import preview](docs/screenshots/theme-import-preview.png)
**Step 2**: every row checked before anything is saved: what is new, what changes (old and new value) and the rows
left out with their problem. Confirm saves the rest, all of them or none.

![Refused file, dark](docs/screenshots/theme-import-refused-dark.png)
**A refused file** says why in plain words; nothing is stored.

![Export dialog](docs/screenshots/theme-export-dialog.png)
**Export**, as Stripe's: the rows of the list as it is filtered and searched, the time zone (the project's
`TIME_ZONE`, the default, or UTC; none to choose on a project in UTC), a date range (radios that say their dates, or
Custom with the date range control, on `ui_export_date_field`), and the columns: "Default" (the list's visible ones)
or "All columns", listed under the choice, or "Custom" (grouped by the admin's fieldsets). Date-time columns are
written in the chosen zone and named so ("created (Europe/Berlin)", "created (UTC)"); a CSV export streams, so a big
one never sits in memory. Over the theme's list, Import and Export open in a dialog (a container); their URLs still
open as pages.

`SuperAppModelAdmin` is django-import-export's `ImportExportModelAdmin`; an admin imports and exports once it names a
resource (`resource_classes = [OrderResource]`). On the theme's list "Import" and "Export" (icon buttons in its
header) open as dialogs over it (Export as a container: `data-ui-dialog`, ui/containers.py); each step is also a page of its own (`/<admin>/<app>/<model>/import/`, `.../export/`), which is
what opens without JavaScript. An admin on unfold's list (see "Which page an admin gets") or with an
`import_template_name` / `export_template_name` of its own keeps django-import-export's pages, with the formats,
limits, storage, permissions and audit below all the same. `ui_exchange_dialogs = False` keeps them for one admin.

- **Columns and templates.** The import lists its columns (name, label, required or not, an example and what goes in
  it, read from the model's fields) and offers a template file per format with every column and one example row
  (`admin:<app>_<model>_import_template`, `.../import-template/<csv|xlsx|json|yaml>/`); the Excel template has a
  second sheet that describes the columns. Override `get_import_columns(request)` (a list of
  `ui.data_exchange.ImportColumn`) for words of your own.
- **Rows with a problem** are listed in the preview and left out; the others can be confirmed.
  `import_partial = False` on an admin: one bad row refuses the whole file. Confirm saves in one transaction, so a
  problem found only then (the data changed since the preview) saves nothing and says so.
- **Formats** (`ui/exchange_formats.py`): CSV, Excel (XLSX), JSON and YAML, with readable names in the format list.
  Reading is bounded: the upload size is checked before it is stored, each format stops at the row limit while it
  reads, an Excel file (a zip) may unpack to at most `SUPERAPP_IMPORT_MAX_UNPACKED_BYTES` (checked before it is
  opened), JSON and YAML must be a list of rows nested no deeper than a table, and YAML anchors and aliases are
  refused. A CSV file that isn't UTF-8 or can't be read says why. Exports put a `'` before text cells a spreadsheet
  would run as a formula (`=`, `+`, `-`, `@`, ...). The project's own `IMPORT_FORMATS`, `EXPORT_FORMATS` or
  `IMPORT_EXPORT_FORMATS` (django-import-export's settings) and an admin's `import_formats` / `export_formats` win;
  wherever they list django-import-export's plain CSV, XLSX, JSON or YAML class, the bounded one is used.
  admin_portal pins `openpyxl` and `PyYAML` so Excel and YAML are available (run `make lock` after updating).
  A limit that is no positive whole number stops `manage.py check` (`admin_portal.E107`).
- **Upload store** (`ui/upload_store.py`). Between the preview and Confirm the file waits in the database
  (`admin_portal.ExchangeUpload`), so Confirm works when it reaches another container or process, without a shared
  folder. It is removed after Confirm, when the preview has nothing to confirm, and when it is older than
  `SUPERAPP_IMPORT_UPLOAD_LIFETIME` (every new upload removes the expired ones; `manage.py clear_import_uploads` does
  it on a schedule). A project's `IMPORT_EXPORT_TMP_STORAGE_CLASS` or an admin's `tmp_storage_class` wins. Run
  `manage.py migrate` after updating.
- **Permissions** are plain Django: an import needs the admin's add and change permissions, an export its view
  permission, each on top of django-import-export's `IMPORT_EXPORT_IMPORT_PERMISSION_CODE` /
  `IMPORT_EXPORT_EXPORT_PERMISSION_CODE` when the project sets them (`"import"` / `"export"` then need the model's
  `import_<model>` / `export_<model>` permission, which the project creates). Without the permission the menu item
  is gone and the page answers 403. For a rule of your own, return the reason from `get_import_refusal(request)`:
  the import is refused with that text, and recorded.
  ```python
  class GroupAdmin(SuperAppModelAdmin):
      resource_classes = [GroupResource]

      def get_import_refusal(self, request):
          return _("Groups come from the directory sync.") if settings.DIRECTORY_SYNC else None
  ```
- **Audit trail.** Every import ("Imported", `data.import`) and export ("Exported", `data.export`) is an entry with
  the model, the format, the file name and the counts (an export also its fields and filters; never a cell value),
  and so is a refused file, a failed import and a denied one (`audit_admin = False` turns them off with the
  admin's other entries).

The resource decides which rows an import can touch: an `id` column updates the row with that id, also one the
admin's `get_queryset` hides. Scope a resource's `get_queryset` (or leave `id` out of its `import_id_fields`) where
that matters.

### Absolute links

Mails, notifications and chat messages need absolute links; never build them from the request's Host header (the
client sends it). Set `SUPERAPP_SITE_URL = "https://admin.example.com"` and use `web_url(path)`:

```python
from superapp.apps.admin_portal.ui.links import web_url

web_url(reverse("admin:index"))  # "https://admin.example.com/portal/"
```

`web_url()` takes a path on this site only (one leading `/`). Without the setting it raises `ImproperlyConfigured` when
called, so a project that never builds such links needs nothing; `manage.py check` warns (`admin_portal.W106`) only
about a value that is set and malformed.

### Date formats

Dates and times read `15.10.2026, 11:21` in German and `15 Oct 2026, 11:21` in English (day first,
24-hour clock) instead of Django's `Oct. 15, 2026, 11:21 a.m.`: `ui/formats/{de,en}/formats.py` set the display
formats; input formats stay Django's. admin_portal sets `FORMAT_MODULE_PATH` only when the project hasn't; set
`FORMAT_MODULE_PATH = None` to keep Django's formats, or a list of your own modules (put `"superapp.apps.admin_portal.ui.formats"`
after yours to keep these for the languages you don't cover).

### Widgets

**Secret fields.** List credential fields on an admin and they render masked, with buttons to reveal and copy the value:
```python
class LLMProviderAdmin(SuperAppModelAdmin):
    secret_fields = ("api_key", "service_account_json")
```
Text and JSON fields get `SecretTextarea` (blurred while it holds a value), all others `SecretInput`.
Both can also be set explicitly as widgets. `PasswordToggleWidget` still works but is deprecated in favour of `SecretInput`.

**Markdown editor.** `MarkdownEditorWidget` is an EasyMDE editor for prompt or instruction text fields, with preview and
side-by-side toggles. EasyMDE and Font Awesome are vendored under `static/admin_portal/vendor/`, so no CDN is needed:
```python
formfield_overrides = {models.TextField: {"widget": MarkdownEditorWidget}}
```

### Inline CSV copy/paste

A `SuperAppTabularInline` can show "Copy as CSV" and "Import from CSV" buttons in its heading: the first copies the
rows as tab-separated text (pastes into a spreadsheet), the second fills the matching rows from the clipboard.
```python
class StepInline(SuperAppTabularInline):
    model = Step
    display_copy_action = True
    display_paste_action = True
```
The inline's template (`admin_portal/edit_inline/tabular.html`) includes `admin/edit_inline/tabular.html` unchanged
(unfold's, or your own override of it) and adds the buttons; nothing of unfold's markup is copied.

### Sidebar

Apps add their sidebar entries in their own `settings.py` by appending, never by assigning `UNFOLD` or its
`SIDEBAR` / `navigation`:
```python
def extend_superapp_settings(main_settings):
    main_settings.setdefault("UNFOLD", {}).setdefault("SIDEBAR", {}).setdefault("navigation", []).append(
        {"title": _("Sample App"), "items": [...]}
    )
```
App settings run in alphabetical order. admin-portal merges its `UNFOLD` defaults into whatever an app sorting
before it (or the project) already set, so this works for every app name.

`UNFOLD["SIDEBAR"]["navigation"]` items (also nested ones, unfold's subnavigation) may have a callable `title`
taking the request; items the user has no `permission` for and groups left without items are hidden.

### Sidebar builder

`sidebar.py` adds entries into groups whose order is fixed, whatever order the apps' settings run in:
```python
from superapp.apps.admin_portal.sidebar import add_sidebar_item, allowed, register_sidebar_group

def extend_superapp_settings(main_settings):
    register_sidebar_group(main_settings, "reports", _("Reports"), order=20)
    add_sidebar_item(main_settings, "reports", {
        "title": _("Open invoices"),
        "icon": "receipt",
        "link": reverse_lazy("admin:billing_invoice_changelist"),
        "permission": "billing.view_invoice",        # or a list (all required), or a callable(request)
        "count": "billing.sidebar.open_invoices",   # or a callable(request) -> number or short text
    }, order=10)
    add_sidebar_item(main_settings, "reports", {
        "title": _("Exports"),
        "items": [                                    # sub-items; the parent needs no link
            {"title": _("Daily"), "link": "/portal/exports/daily/", "permission": allowed("billing.export_invoice")},
        ],
    }, order=20)
```
- Groups are sorted by `order`, items by theirs (smaller first); ties are broken by group key and link, so the
  result is the same in every project. A group used before anyone declared it is created after the declared ones.
- The project names, orders or renames groups in its own settings, before the apps run; this wins over what the apps
  declare: `SUPERAPP_SIDEBAR_GROUPS = [{"key": "reports", "title": _("Reports"), "order": 5}]`. Unfold's group options
  (`separator`, `collapsible`) can be given there or to `register_sidebar_group`.
- A permission given as text with one dot (`"app_label.codename"`) is a Django permission; pass a callable for
  anything else (unfold reads other text as an import path).
- `count` is computed per request, only for items the user may see, and shown as the item's badge (0 or None show
  none). If it raises, the error is logged and the item shows no badge: the sidebar still renders. Keep it cheap
  (one indexed count): it runs on every admin page. Unfold shows badges on top-level items only.
- Titles are shown as text (escaped); wrap a title in `format_html` / `mark_safe` yourself to show HTML.
- Groups appended the old way (the pattern under "Sidebar") have no `order`: they count as 500 and keep their order
  among themselves. A project that only appends sees no change.

### Search palette

Unfold's search palette (Cmd/Ctrl+K) finds the models whose name matches. admin-portal sets its
`UNFOLD["COMMAND"]["search_callback"]` to `search.search_callback`, which adds what the user may open:
- the sidebar's pages and sub-items, by title;
- "New …" for the models the user may add;
- the list actions (`actions_list`) of the models the user may view, as unfold's action permissions allow.

Results come grouped by kind, "Go to" first (Settings pages: `Settings › Mail`, drawn as a breadcrumb path), with
the words typed in bold; the keys move over the results as soon as they come in.

The palette never runs an action: a result links to the action only when a GET can't run it (the action has a
dialog, is marked `@shows_own_page`, or POST-only actions are on and the GET asks first); otherwise it links to the
list where the action's button is. Unfold caches each user's results for five minutes.

A `search_callback` set before admin-portal's settings run wins (call `search_callback(request, term)` from your own to keep them). For records, turn on unfold's
own `UNFOLD["COMMAND"]["search_models"]` (it uses each admin's search fields and queryset).

### Top bar and keys

- **Create menu** (the "+" circle): "New <model>" for the models the person may add, the sidebar's first, at most 8.
  Each opens its add form in the drawer (an admin with `ui_editor = "document"`: as a page) and may say what it makes
  in one line: `ui_create_description = _("Bill a customer for one-off items")` on the `ModelAdmin`.
- **Keys**: `/` or Cmd/Ctrl+K search, `N` the page's create action, `[` the sidebar, Esc the top layer, and chords: `g`
  then a key opens a sidebar page (`g h` the start page, `g ,` Settings, then a key per page from its words; a sidebar
  item may name its own with `"shortcut": "p"`), `c` then a key a Create menu entry (`c c` New customer). `?` opens
  the keyboard shortcuts drawer (`admin:ui_shortcuts`, `/<admin>/ui/shortcuts/`), which lists them all and has the
  person's "Enable keyboard shortcuts" switch (`UserPreference.shortcuts`): off, only `?` and Cmd/Ctrl+K work.
- **Settings gear**: in the accent, with `aria-current="page"`, on every page under `admin:settings`.
- **Favicon**: without `UNFOLD["SITE_FAVICONS"]` every page links the site's mark (`admin:ui_favicon`,
  `/<admin>/ui/favicon.svg`: `SITE_SYMBOL` on a tile in the accent), so browsers stop asking for `/favicon.ico`.

Run `manage.py migrate` after updating (`0006_dashboardlayout` adds the switch).

### Dashboards

A dashboard is a grid of widgets each person arranges: "+ Add" opens "Add charts" (live previews grouped by app,
ticked when on the dashboard; Apply), "Edit" lets them drag cards (or Space, the arrows, Space; Esc cancels) and
remove them; every change is kept at once in `admin_portal.DashboardLayout` (one row per person and dashboard). The
toolbar's date range, interval and comparison feed every widget. Each widget is its own cached fragment
(`admin:ui_dashboard_widget`: computed once per filters, audience and `version`, then `ETag` / 304), with its
skeleton while it loads and a dashed "No data" when it has nothing to show.

```python
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.ui.dashboard import DashboardPage, register_widget


def signups(query):  # a WidgetQuery: request, window (the dates and the comparison), filters, now
    return {"value": User.objects.filter(date_joined__range=(query.window.start, query.window.end)).count()}


register_widget(
    "signups", _("New sign-ups"), compute=signups, page="home", span=2, kind="metric",
    template="myapp/widgets/signups.html", permission="auth.view_user", group=_("People"), default=True,
)  # in AppConfig.ready()


class HomePage(DashboardPage):  # a page with nothing but the dashboard; or include ui/dashboard/overview.html
    dashboard = "home"
    title = dashboard_title = _("Overview")
```

- **`register_widget(slug, title, *, compute, page="home", span=2|3, kind="metric"|"chart"|"list", ...)`**: `span` is
  how many of the 6 columns it takes; `kind` picks its skeleton. Draw it with `template` (context: `data`, `widget`,
  `query`) or `render(data, query)`; a metric with `render` and no template is its own card. More: `permission` (a
  permission, several, or a callable of the request; a widget the person may not see is never computed nor offered), `group` (its heading in
  "Add charts"), `info`, `href` + `link_label` (the card's foot link), `empty(data)`, `default` (on a new person's
  dashboard; none marked: all), `filtered=False` (ignores the toolbar), `per_user`, `timeout` (seconds kept),
  `version` (a callable: a new value leaves the kept numbers behind). `unregister_widget(page, slug)` removes one.
- **Lists**: a list widget's `compute` may return `Rows(rows, total)` (`from superapp.apps.admin_portal.ui.dashboard
  import Rows`): its template iterates it as the rows, and the card's foot reads "5 of 10 results" (the count links to
  `href`) instead of "View more". Rows look like `<ul class="el-wlist"><li><span class="el-wlist-main"><a>…</a><span
  class="el-wlist-sub">…</span></span><span class="el-wlist-end">…</span></li></ul>`.
- **`DashboardPage`** (a `UIPage`): `dashboard`, `dashboard_title`, `show_filters`. A page of its own includes
  `ui/dashboard/overview.html` with the context's `dashboard` and defines the grid's partial, so Apply reloads only
  the grid: `{% partialdef dashboard-grid %}{% include "ui/dashboard/grid.html" %}{% endpartialdef %}`.
- **Filters**: `ui.dashboard.DashboardFilters(request.GET)` reads `start` / `end` (the shared date range control),
  `interval` (only those that fit the range) and `compare`; `window()` gives the dates.

The showcase's Overview is one (`example/superapp/apps/showcase/widgets.py`). Run `manage.py migrate` after updating.

### Custom admin pages

`extend_superapp_admin_urlpatterns` takes `{"path", "view", "name"}` dicts, which are wrapped as admin pages with the
sidebar and app list in their context, or ready-made `URLPattern` objects, which are used as they are.

### POST-only admin actions

Unfold's list, detail and row actions are links, so an action would run on a plain GET: a link anywhere (a chat
message, an intranet page) could make a signed-in admin run it. Every action of a `SuperAppModelAdmin` runs only on
a POST (CSRF-checked). A GET of an action URL shows a
confirmation page whose button POSTs the action (red for `variant=ActionVariant.DANGER`); other methods get 405.
Actions with an Unfold dialog keep their dialog. Actions that only open a page or redirect to one (a preview, a log
view, an external UI) must stay links: mark them with `@shows_own_page` above `@action`:
```python
from superapp.apps.admin_portal.utils.post_actions import shows_own_page

@shows_own_page
@action(description=_("Open Dev UI"), url_path="open-dev-ui")
def open_dev_ui(self, request, object_id): ...
```
An admin can opt out with `post_only_actions = False` and override `action_confirm_template` (default
`admin_portal/action_confirm.html`). An unmarked action that only opens a page asks first (the confirmation page):
mark it with `@shows_own_page`.

The guard finds the action URLs through unfold 0.111 internals. If an unfold version changes them, it fails closed:
the admin refuses to build its URLs (`ImproperlyConfigured`) and `manage.py check` reports `admin_portal.E001`,
instead of serving the actions unguarded. Keep django-unfold at the version in `requirements.txt`.

### Server-Timing

```python
SUPERAPP_SERVER_TIMING_SLOW_MS = 500   # default 500; None turns the slow-request log off
```
Responses get a `Server-Timing` header (query count, database time, total time; the browser's network panel shows it)
for staff users, and for everyone when `DEBUG` is on. Requests slower than the threshold are logged as warnings on
`superapp.apps.admin_portal.middleware.server_timing`. The middleware is in `MIDDLEWARE` right after
`SecurityMiddleware`. Subclass `ServerTimingMiddleware` and override
`shows_timing(request)` for other visibility rules.

### Audit trail

Who did what, when and from where, in an append-only table (`AuditEvent`). Run `manage.py migrate` after updating:
the component ships the table and, on PostgreSQL, a trigger that refuses `UPDATE` and `DELETE` of audit rows for every
role, the table's owner included (the model and its queryset refuse it too; `TRUNCATE` stays possible for
`manage.py flush` and test databases). Deleting a user keeps their entries: `actor` has no database constraint and
`actor_label` keeps the name.

**Written automatically:**
- every add, change and delete on a `SuperAppModelAdmin` page (the changed fields' labels and inline rows, never their
  values; a save that changed nothing writes nothing), every Django bulk action (the selected IDs) and every unfold list,
  row, detail, submit-line and hidden action (failed when it raises, denied on `PermissionDenied`; dialog actions when
  submitted; `@shows_own_page` actions are not recorded). `audit_admin = False` turns this off for one admin;
- sign-ins, sign-outs and failed sign-ins, from Django's own authentication signals (the admin login, django-allauth,
  any view that calls `login()` or `authenticate()`).

**Written by your code** for what a generic entry can't say:
```python
from superapp.apps.admin_portal.audit import Result, acting, record

record("invoices.send", request=request, obj=invoice, details={"to": invoice.email})
record("imports.run", result=Result.FAILED, details={"reason": "file too large"})
with acting(label="nightly-sync"):  # a command or background job names itself
    record("sync.done", details={"rows": 120})
```
`record()` called without `request` still names the signed-in user and address of the current request (the
`AuditContextMiddleware`, added after Django's `AuthenticationMiddleware`). When your code records an entry while an
admin page saves, the automatic entry for that save is left out. Values under secret-looking keys (`password`,
`token`, `api_key`, ...) become `[redacted]`, and `details` is bounded: long strings, long lists and deep nesting are
cut, anything still larger than `SUPERAPP_AUDIT_DETAILS_MAX_BYTES` (default 8192) is replaced by a preview.

**Names on the page.** Admin entries are named by the page itself ("Added: invoice", "Ran “Send” on invoice").
Your own keys show as a readable form of the key (`billing.export_ran` becomes "Billing: export ran",
`something_custom` becomes "Something custom"), or as the label your app registers for them in its
`AppConfig.ready()`:
```python
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.audit import register_action_labels

class BillingConfig(AppConfig):
    def ready(self):
        register_action_labels({"billing.export_ran": _("Invoices exported"), "invoices.send": _("Invoice sent")})
```
An entry about a record (`obj=`) shows in that record's "Recent activity", with `details["summary"]` (one short
sentence: "€10.00 EUR · Customer asked by phone.") under its label.

Labels are looked up when the page is shown, so the order in which apps start doesn't matter, and entries recorded
before the label existed get it too. Use `gettext_lazy`. A registered label also replaces a built-in name (e.g.
`auth.sign_in`). The CSV export and the entry's tooltip keep the raw key.

**The page** (Administration > Audit events, `/portal/admin_portal/auditevent/`) needs `admin_portal.view_auditevent`;
tabs for all entries, changes, sign-ins and failures, filters, search and a read-only entry page. "Export CSV" exports
the filtered list (cells that a spreadsheet would run as a formula are prefixed with `'`), needs
`admin_portal.export_auditevent` and is itself recorded. No sidebar entry is added; to add one with the sidebar
builder (or append the same dict to a group the old way):
```python
add_sidebar_item(main_settings, "administration", {
    "title": _("Audit trail"), "icon": "history", "link": reverse_lazy("admin:admin_portal_auditevent_changelist"),
    "permission": "admin_portal.view_auditevent",
})
```

**Client address.** `REMOTE_ADDR`, unless the connection comes from a proxy in `SUPERAPP_AUDIT_TRUSTED_PROXIES`
(networks, e.g. `["172.16.0.0/12"]`): then the right-most `X-Forwarded-For` entry that isn't a trusted proxy. Without
the setting the header is never believed, so a client can't name any address it likes.

**Forwarding to syslog / a SIEM** (off by default):
```python
SUPERAPP_AUDIT_FORWARDING = {
    "host": "siem.example.com",
    "port": 6514,
    "protocol": "tls",  # "tls" (default), "tcp" or "udp" (old servers only: lost datagrams are lost for good)
    "ca_file": "/etc/ssl/siem-ca.pem",  # tls: the CA of the server's certificate (default: the system CAs)
    "tag": "superapp-audit",
}
```
While it is set, each entry also gets an outbox row in the same transaction. `manage.py forward_audit_events` sends
the outbox in order (RFC 6587 octet counting on tcp/tls) and removes the rows only after the batch went out: run it
with `--loop 5` as a sidecar, or call `superapp.apps.admin_portal.audit.forwarding.forward_all()` from a periodic
Celery task. An entry whose transaction commits late is still sent (there is no cursor to fall behind), and an
unreachable server leaves the entries queued for the next run. Rows queued while forwarding was on stay queued if it
is turned off, and go out when it is turned on again.

### Health check

The health checks, `/healthz`, `/readyz`, the Platform health page and `manage.py health` are the health component
(`superapp.apps.health`, its own repository) since this version; admin-portal works without it. With it installed,
this app's `health.py` adds one check, `storage` ("File storage", not critical).

It only reads: it asks the default storage whether `health-probes/read-probe.txt` exists (one `exists()` call, a HEAD
request on S3 with django-storages) and passes when the storage answers, found or not, so nothing is written on every
check. On S3 a missing object answers 404 only with `s3:ListBucket`; without it S3 answers 403 and the check fails, so
either allow it or point `SUPERAPP_HEALTH_STORAGE_PROBE_KEY` at an object that exists (it must then be found):
```python
SUPERAPP_HEALTH_STORAGE_PROBE_KEY = None       # e.g. "health/probe.txt": an existing object the check asks for
```
A project that doesn't want the check removes it with `unregister("storage")` (from `superapp.apps.health`) in its
own app's `ready()`.

### Notifications

A bell in the top bar tells each person about things that happened away from their screen: an accent dot while
something is unread, a panel of the newest (All · Action required · Updates) and the Notifications page
(`admin:notifications`, `/portal/notifications/`). Your code creates them; nothing else does:

```python
from django.urls import reverse
from django.utils.translation import gettext as _

from superapp.apps.admin_portal.notifications import Kind, mark_read, notify, recent, unread_count

notify(payout.owner, _("Payout failed"), body=_("The bank refused it. Update the bank details to send it again."),
       kind=Kind.ACTION_REQUIRED, level="critical", link=reverse("admin:billing_payout_change", args=[payout.pk]))
notify(User.objects.filter(groups__name="Finance"), _("Export ready"))   # a user, a queryset or a list of users
```

- **`notify(recipients, title, *, body="", kind="update", level="info", link="")`** returns the `Notification` rows it
  made, one per person, in one insert. `kind` is `"action_required"` (something must be done: unread ones sort first)
  or `"update"`; `level` is `"info"`, `"success"`, `"warning"` or `"critical"`. `link` is a path on this site; a link
  to another site, a title over 140 characters or an unknown kind or level raises `ValidationError` before anything
  is written. People who turned that kind off in the app (Settings › Notifications, `admin:settings_notifications`) get none.
- **`mark_read(user, ids=None)`** (None: all; others' ids are passed over), **`unread_count(user)`** (kept per person
  in the shell's cache, `SUPERAPP_UI_CACHE`, and forgotten on every change), **`recent(user, kind=None, limit=20)`**.
- **Live without websockets.** While a tab is visible its bell asks every 30 seconds whether anything changed
  (`admin:notifications_poll`, answered 304 from the cache while nothing did); something new swings the bell once and
  shows a toast with its title. The poll doesn't keep an idle session alive.
- **Each person's own.** Every notification view is the signed-in person's: another person's id answers 404, changes
  are CSRF-checked POSTs, and a row's link is checked again when it is drawn. Opening a row marks it read.
- **Email** is a recorded preference only (`admin_portal.NotificationPreference.email`, per person and kind; no
  choice yet means in the app, not by email): admin-portal sends no notification mail. A project that mails them reads
  `notifications.services.preferences_of(user)`.

The table is `admin_portal.Notification`, with the preferences `admin_portal.NotificationPreference`: run
`manage.py migrate` after updating.

### Settings

**Settings** (`admin:settings`, `/portal/settings/`, the top bar's gear and Administration > Settings) is an index of
cards: the person's own settings under "Personal settings" (open to everyone the admin lets in), then every settings
group they may see under its heading. A search filters the cards as you type (`?q=` without scripts); the search
palette (Cmd/Ctrl+K) also lists each page the person may open under "Go to" ("Settings › Mail"). Each card opens a
page of its own, with the breadcrumb "Settings" (its ancestors only) above its title:

- **A group's page** (`admin:settings_group`, `/portal/settings/<key>/`; `admin:settings_save` is the same URL under
  its older name, and `?open=<key>` links go to it): a section per fieldset (`settings_fieldsets` below), each a form
  of its own: its heading, rows with the label on the left, then **Cancel** and **Save**, both disabled until that
  section changes. Save posts only that section (`_section=<n>`; a POST without it saves every field, as older forms
  did): its fields are validated alone (a `ModelForm` of that fieldset's fields, the model's `clean()` included),
  its errors show in that section, and a saved change goes through the change handler, audited, with a toast. With
  htmx only that section comes back, so the other sections keep what was typed in them. Leaving the page with a
  changed section asks first ("Leave without saving changes?"). Without the change permission the controls are
  disabled, each with a tooltip saying why, under "You can view these settings. Ask an administrator to change
  them."; a POST is refused (403).
- **Profile** (`admin:settings_profile`, `/portal/settings/personal/profile/`): the first and last name (the user
  model's own fields, when it has them; saved with the section's Save; a change is audited as
  `account.profile_changed`). The sign-in name and the email address are only shown, never changed there: they are
  how people sign in, so a stolen session must not change them. "Change in account settings" links to the first
  `UNFOLD["ACCOUNT"]["navigation"]` page (the authentication component's), when there is one.
- **Appearance** (`admin:settings_appearance`, `/portal/settings/personal/appearance/`): mode (Light / Dark / System),
  density, motion and page width (Centred or Full width) as tiles, and the language; the same preferences as the
  account menu. The theme is the
  project's (`SUPERAPP_THEME`) and only shown.
- **Notifications** (`admin:settings_notifications`, `/portal/settings/personal/notifications/`): per kind of
  notification, in the app and by email.

Appearance and Notifications apply each choice at once: htmx posts that one value to
`admin:settings_appearance_apply` / `admin:settings_notifications_apply` (POST only, exactly one field, validated by
the same form), the page takes it before the answer, and a toast says "Saved", or "Couldn't save" and the choice goes
back. Without scripts these pages show a Save that posts every value. `admin:settings_personal`
(`/portal/settings/personal/`, the older one-page address) goes to Profile.

A page of your own with a form to guard against leaving unsaved: mark the form and include the dialog once.

```html
<form method="post" data-dirty-guard x-data="elDirtyForm" ...>
    ...
    <button type="reset" class="el-btn" data-dirty-cancel>{% translate "Cancel" %}</button>
    <button type="submit" class="el-btn el-btn-primary" data-dirty-save>{% translate "Save" %}</button>
</form>
{% include "ui/components/leave_guard.html" %}
```

The buttons are enabled only while the form has changes; Cancel puts the starting values back; a link, the sidebar,
Back or another form that loads a page asks first, and a reload or closing the tab gets the browser's own question
(DESIGN_SYSTEM.md §9 "Dirty form" has the details, and `confirmLeave()` for a component's own close button).

#### Settings groups

An app keeps its settings in a **settings group**: one model with exactly one row, in the app that uses it, with a
card on the index and a page of its own.

![The Settings page](docs/screenshots/settings-page.png)

```python
from django.db import models
from django.utils.translation import gettext_lazy as _

from superapp.apps.admin_portal.settings_groups.models import SettingsGroup


class BillingSettings(SettingsGroup):
    settings_label = _("Billing")
    settings_description = _("Invoice numbers and payment terms")
    settings_section = _("Billing")       # the heading it is listed under (default "General")
    settings_icon = "receipt"             # a Material Symbols name
    settings_fieldsets = (                # the page's sections (default: one with every field)
        (_("Numbers"), {"fields": ("invoice_prefix", "payment_days"), "description": _("How invoices are numbered.")}),
        (_("Payment provider"), {"fields": ("api_key",)}),
    )
    secret_fields = ("api_key",)          # never shown: "set" or "not set", an empty input keeps it
    audit_values = ("invoice_prefix",)    # old and new values in the audit entry (others: only the field's name)

    invoice_prefix = models.CharField(_("Invoice prefix"), max_length=10, default="INV")
    payment_days = models.PositiveIntegerField(_("Payment terms (days)"), default=30)
    api_key = models.CharField(_("Payment provider API key"), max_length=200, blank=True, default="")

    class Meta(SettingsGroup.Meta):
        verbose_name = _("billing settings")


BillingSettings.load().payment_days
```
- **One row.** Its `Meta` must inherit `SettingsGroup.Meta` (a database constraint keeps the primary key at 1), and
  every field needs a default: after `migrate` each group gets its row with its defaults, so `load()` answers the
  same before and after the first save. A group is never deleted. `manage.py check` names a group that breaks a rule
  (`superapp_settings.E001`–`E005`).
- **Reading.** `load()` returns a copy of the row. Each process keeps the groups it read until a save moves the
  group's version (bumped in the same transaction), so every process (web, workers, commands) sees a change at its
  next read; within one web request the versions of all groups cost one query. No cache service is involved.
- **Who may see and change it.** The model's Django permissions: `<app_label>.view_<model>` to see it read only,
  `change_<model>` to change it (groups have no add or delete permission); superusers have both. Set
  `view_permission` / `change_permission` on the group to use other permissions. Without the view permission the
  group has no card and its page answers 404; without the change permission its page is read only and a save 403.
  The sidebar item is shown to staff users who may see at least one group.
- **Audited.** Every saved change writes an audit entry `settings.changed` (Audit trail > Changes) with the changed
  fields' labels, and the old and new values of `audit_values`; a secret's value never.
- **The forms**: one per section, made from that fieldset's fields (without `settings_fieldsets`, one section with
  `settings_fields`, else every field) with the admin's widgets (yes/no fields as checkboxes: they apply with the
  section's Save) and the model's own checks (`clean()`, validators: the model's `clean()` sees the whole row, the
  section's new values and the others as saved). `settings_form` takes a `ModelForm` of your own (subclass
  `settings_groups.forms.SettingsGroupForm` to keep the secret fields' handling); it is made per section too, so a
  check across fields belongs in the model's `clean()`, or its fields in one fieldset. `state()` returns a word shown next to the title (e.g. "On"), `is_shown()` hides
  a group, `applied(request)` runs after a change was saved. A group can't be called `personal`, the personal page's
  address.

![A saved change](docs/screenshots/settings-saved.png)

**Built-in groups.**
- **General**: the site name (the sidebar and the browser title; empty: `SUPERAPP_SITE_NAME`) and the time zone every
  admin page shows its times in (empty: `TIME_ZONE`), applied by `settings_groups.general.TimeZoneMiddleware`.
- **Mail**: an SMTP relay (server, port, STARTTLS / TLS, user name, password, sender address) and "Send a test mail".
  admin-portal sets `EMAIL_BACKEND = "superapp.apps.admin_portal.settings_groups.mail.EmailBackend"` unless the
  project or an app sets its own (then the page hides Mail). While Mail is off, that backend sends through
  `SUPERAPP_SETTINGS_MAIL_FALLBACK_BACKEND`: Django's SMTP backend with the `EMAIL_*` settings when the project sets
  `EMAIL_HOST`, else Django's console backend. Without a configured mail provider every email is printed to the log,
  nothing is sent (tests, harness projects and dev never mail real people; tests use Django's in-memory backend). The
  password is stored as typed: protect the database and its backups like the rest of the project's secrets.

![A settings group's page (Mail), dark mode](docs/screenshots/settings-groups-dark.png)

**Changes that need approval.** The page hands every change to the class named in `SUPERAPP_SETTINGS_CHANGES`
(default `settings_groups.changes.DirectChanges`, which applies it at once). A project that wants a second person to
approve settings subclasses it: `submit(change)` stores the change and returns `Outcome(applied=False, message=...)`;
`state(request, group)` returns the word shown next to the group while a change waits ("Waiting for approval"); when
the change is approved, call `settings_groups.changes.apply_change(change)`, which saves, audits and runs `applied()`
exactly like a direct change.

```python
SUPERAPP_SETTINGS_CHANGES = "superapp.apps.admin_portal.settings_groups.changes.DirectChanges"  # default
SUPERAPP_SETTINGS_SIDEBAR_GROUP = "administration"   # the sidebar group of the Settings item; None: no item
SUPERAPP_SETTINGS_MAIL_FALLBACK_BACKEND = "django.core.mail.backends.smtp.EmailBackend"  # while Mail is off
# (default: SMTP when EMAIL_HOST is set, else the console backend: printed to the log, nothing sent)
```

![The audit entry of a change](docs/screenshots/settings-audit.png)

The groups are a Django app of their own inside admin-portal (`superapp.apps.admin_portal.settings_groups`, label
`superapp_settings`, added to `INSTALLED_APPS` by admin-portal's settings) with their own migrations: run
`manage.py migrate` after updating.

### Error pages

`errors/` renders 400, 403, 404, 413, 429, 500, 503 and a refused form (CSRF) in the admin's look (the sign-in
page's card, `admin_portal/layouts/auth.html`, in the project's theme), each with a way back: the page the person came from (only when it is
this site), the admin's start page, or the sign-in page with `next` when the session ended. The pages render
without the request's context processors, the session or the database, so the 500 page also shows while the
database is down; when even that fails the answer is the status in plain words. They never show a traceback, the
exception's text or the requested path. Opt-in: the project wires them in its root URLconf (`superapp/urls.py`)
and settings:
```python
# superapp/urls.py
handler400 = "superapp.apps.admin_portal.errors.bad_request"
handler403 = "superapp.apps.admin_portal.errors.permission_denied"
handler404 = "superapp.apps.admin_portal.errors.page_not_found"
handler500 = "superapp.apps.admin_portal.errors.server_error"

# superapp/settings.py
CSRF_FAILURE_VIEW = "superapp.apps.admin_portal.errors.csrf_failure"
```
`bad_request` answers a form over `DATA_UPLOAD_MAX_MEMORY_SIZE` with the 413 page. The CSRF page shows Django's
reason only with `DEBUG` on. `too_many_requests` is a 429 view for rate limiters (a URL of your own, or a
library's handler taking `request, exception`). The templates are `admin_portal/errors/<status>.html` (and
`csrf.html`); a project's own `404.html`, which Django's default handler renders, can be
`{% extends "admin_portal/errors/404.html" %}` alone. allauth renders `429.html` for its rate limits: the same
one line in a project template `429.html` gives it this look.

### Request body limits

`middleware/body_limit.py` measures every request body by its declared `Content-Length` before anything reads it (before the
CSRF check and the form parsing), and answers 413 with the page above, the body unread. It is always on, with these
limits; `SUPERAPP_BODY_LIMITS` raises or lowers them (only the keys you name change):
```python
SUPERAPP_BODY_LIMITS = {
    "anonymous": 64 * 1024,           # not signed in (sign-in, second factor): bytes
    "signed_in": 10 * 1024 * 1024,    # signed in: the largest file or form a page takes
    "uploads": [(r"/portal/files/document/import/", 50 * 1024 * 1024)],  # POST paths (whole-path regex) that take more
    "api": [(r"/api/v1/.*", 1024 * 1024)],  # paths without a session (token or key APIs) that take more than "anonymous"
    "anonymous_seconds": 10,          # the whole body of a request without a session within this time (gunicorn)
    "places": {"readers": 4, ...},    # bodies arriving at once per process, see middleware/body_limit.py; None: no limit
}
```
The defaults: 64 KB without a session, 10 MB signed in, no upload or API paths, 10 seconds, 4 places. The graphql
app adds `/graphql` to "api" with its own limit (`DATA_UPLOAD_MAX_MEMORY_SIZE`, 10 MB), for clients that send a token.
A body without a length (chunked) or with a length that is no plain number is refused. The signed-in limits get
64 KB more for the form around the file. A value that is no limit stops `manage.py check` (`admin_portal.E002`),
never "no limit" (`False` included: raise a limit instead). The middleware is always in `MIDDLEWARE` (after the
session and locale middleware, before CSRF). List `superapp.apps.admin_portal.middleware.body_limit.SpoolingHandler` in
`FILE_UPLOAD_HANDLERS` (in place of Django's `TemporaryFileUploadHandler`) to remove spooled upload files when a
request ends, also a failed one. With "places" on, a process lets only a few bodies arrive at once (sized for
gunicorn's 6 threads; one client address can't take them all) and answers 503 with `Retry-After` when none is
free. Under an ASGI server (uvicorn, the default-project's) the server has received the whole body before Django
runs: the limits still refuse it before the CSRF check, the parsing and the view, but limit the raw body size at
the reverse proxy too.

### Management commands

- `forward_audit_events [--loop SECONDS]`: sends queued audit entries to `SUPERAPP_AUDIT_FORWARDING` (see Audit trail).
- `configure_s3_cors`: allows `GET`/`HEAD` from `CSRF_TRUSTED_ORIGINS` and `SITE_URL` on the `S3_PUBLIC` bucket.
- `clear_import_uploads`: removes import files older than `SUPERAPP_IMPORT_UPLOAD_LIFETIME` (see Import and export).
- `list_all_permissions`, `list_all_urls_patterns`, `truncate_all_models <app>`.

### Deprecated

- Record pages that edit in place (moved here when record pages became read-only; see "Record pages"):
  "![Editing a card](docs/screenshots/theme-edit-card.png) **Editing**: unfold's and the component's widgets inside
  the card (here `secret_fields` and `MarkdownEditorWidget`)." The `?edit=<n>` links and `ui_card_swap` are gone:
  link to `?_fieldset=<slug>` or `?_edit=1`.

- `static/admin_portal/js/tabular_inlie_import_export.js` (misspelled) is a copy of
  `tabular_inline_import_export.js`, which `SuperAppTabularInline` now loads. Point your own `Media` at the new name;
  the old copy will be removed in a later version. Load only one of the two: both bind the same import/export handlers.
- `PasswordToggleWidget`: use `SecretInput`.
- `{% icon ... stroke=... %}`: the line weight follows the size (`ui/icons.py` `stroke_for`), so `stroke=` is
  ignored. The tag still accepts it so your templates keep rendering; drop the argument, it will be refused in a
  later version.
