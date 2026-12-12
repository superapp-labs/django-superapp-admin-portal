## Fixed
- A drawer or dialog with a markdown editor (`MarkdownEditorWidget`) opens at its size: the skeleton counted the
  editor as a text area (52 px) and the dialog grew by about 290 px when the form came. The widget now says its
  height (`skeleton_px`): its toolbar, the editor at its least height for its `rows` and the status bar.
