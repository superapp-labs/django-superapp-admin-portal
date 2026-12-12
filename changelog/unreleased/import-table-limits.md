## Security
- An import file can't make a big table from a small file. No row is padded past `SUPERAPP_IMPORT_MAX_COLUMNS`
  (default 500): a 20 KB CSV with a 20,000-column header, or a 5 KB Excel file that declares its sheet 18,278 columns
  wide, used to build millions of empty cells in the web worker. The text of all cells together is at most
  `SUPERAPP_IMPORT_MAX_CHARS` (default 10,485,760 characters), so one shared string of an Excel file can't fill
  every cell. An Excel file with any part that declares XML entities (a DOCTYPE, whatever the part's name, after any
  comment, in any encoding) is refused before it is opened: the entities expanded a 5 KB file into a cell of a
  million characters. Each refusal says why, in plain words.
- An Excel file's XML is counted with expat before openpyxl reads any of it, as the XML says it, not as the file
  declares its size: a row of more than `SUPERAPP_IMPORT_MAX_COLUMNS` cells or with a cell past that column, a row
  numbered past Excel's last, more shared strings than the largest table has cells, or too many elements in a cell
  or besides the cells, is refused before openpyxl builds it. A sheet that declared itself small, or declared no
  size, used to have a row of millions of cells built in memory before the column limit applied.

## Upgrade notes
- Imports refuse a file with more than 500 columns or more than 10,485,760 characters of text. A project that
  imports wider or larger files raises `SUPERAPP_IMPORT_MAX_COLUMNS` or `SUPERAPP_IMPORT_MAX_CHARS`.
