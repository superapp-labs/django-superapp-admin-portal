## Security
- An import file can't make a big table from a small file. No row is padded past `SUPERAPP_IMPORT_MAX_COLUMNS`
  (default 500): a 20 KB CSV with a 20,000-column header, or a 5 KB Excel file that declares its sheet 18,278 columns
  wide, used to build millions of empty cells in the web worker. The text of all cells together is at most
  `SUPERAPP_IMPORT_MAX_CHARS` (default 10,485,760 characters), so one shared string of an Excel file can't fill
  every cell. An Excel file with any part that declares XML entities (a DOCTYPE, whatever the part's name, after any
  comment, in any encoding) is refused before it is opened: the entities expanded a 5 KB file into a cell of a
  million characters. Each refusal says why, in plain words.

## Upgrade notes
- Imports refuse a file with more than 500 columns or more than 10,485,760 characters of text. A project that
  imports wider or larger files raises `SUPERAPP_IMPORT_MAX_COLUMNS` or `SUPERAPP_IMPORT_MAX_CHARS`.
