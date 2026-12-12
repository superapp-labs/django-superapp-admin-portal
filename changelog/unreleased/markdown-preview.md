## Security
- `MarkdownEditorWidget`'s preview and side-by-side views keep only what markdown itself makes: its tags, their own
  attributes, and http, https and mailto links. Raw HTML in the stored text, Alpine `x-*` directives included, used to
  reach the page of whoever previewed it, where the theme's Alpine ran those directives in that person's session. The
  editor is also marked `x-ignore`, so Alpine never reads anything in it.

## Upgrade notes
- Raw HTML in a markdown field no longer shows in the editor's preview (only its text does); the stored text is
  unchanged. Run collectstatic: `markdown_editor.js` and `markdown_editor.css` changed.
