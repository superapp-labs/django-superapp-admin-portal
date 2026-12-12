"""An import file can't make a big table (ui/exchange_formats.py): no row is padded past the column limit, the text of
all cells together is bounded, and an Excel part that declares XML entities is refused, whatever its name."""

import io
import zipfile

import tablib
from django.test import SimpleTestCase, override_settings

from ..ui import exchange_formats as fmt
from ..ui.checks import check_import_limits
from ..ui.exchange_formats import FileRefusedError

SHEET_PATH = "xl/worksheets/sheet1.xml"
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
SHEET = (
    f'<worksheet xmlns="{MAIN}"><sheetData>'
    '<row r="1"><c r="A1" t="inlineStr"><is><t>name</t></is></c></row>'
    '<row r="2"><c r="A2" t="inlineStr"><is><t>&e;</t></is></c></row>'
    "</sheetData></worksheet>"
)
DOCTYPE = '<!DOCTYPE worksheet [<!ENTITY e "x">]>'


def _xlsx(rows, headers=("name",)):
    return tablib.Dataset(*rows, headers=list(headers)).export("xlsx")


def _with_parts(xlsx: bytes, parts: dict[str, bytes]) -> bytes:
    """The workbook with these parts replaced or added, by name."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(xlsx)) as source, zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in source.infolist():
            if item.filename not in parts:
                archive.writestr(item, source.read(item))
        for name, data in parts.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _one_shared_string(text: str, cells: int) -> bytes:
    """A sheet whose cells, after the header, all show one shared string, stored once."""
    base = _xlsx([("x",)])
    with zipfile.ZipFile(io.BytesIO(base)) as archive:
        types = archive.read("[Content_Types].xml").decode()
    rows = "".join(f'<row r="{n}"><c r="A{n}" t="s"><v>1</v></c></row>' for n in range(2, cells + 2))
    header = '<row r="1"><c r="A1" t="s"><v>0</v></c></row>'
    sheet = f'<worksheet xmlns="{MAIN}"><sheetData>{header}{rows}</sheetData></worksheet>'
    strings = f'<sst xmlns="{MAIN}"><si><t>name</t></si><si><t>{text}</t></si></sst>'
    shared = "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"
    types = types.replace("</Types>", f'<Override PartName="/xl/sharedStrings.xml" ContentType="{shared}"/></Types>')
    parts = {SHEET_PATH: sheet, "xl/sharedStrings.xml": strings, "[Content_Types].xml": types}
    return _with_parts(base, {name: text.encode() for name, text in parts.items()})


def _declared_width(xlsx: bytes, ref: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(xlsx)) as archive:
        sheet = archive.read(SHEET_PATH).decode()
    start = sheet.index("<dimension ")
    sheet = sheet[:start] + f'<dimension ref="{ref}"/>' + sheet[sheet.index("/>", start) + 2 :]
    return _with_parts(xlsx, {SHEET_PATH: sheet.encode()})


class ColumnLimitTests(SimpleTestCase):
    def test_a_wide_csv_header_is_refused(self):
        with self.assertRaisesMessage(FileRefusedError, "Too many columns: at most 500 per import."):
            fmt.CsvFormat().create_dataset("name" + "," * 500 + "\nx\nx\n")  # 501 columns, each row padded to them

    @override_settings(SUPERAPP_IMPORT_MAX_COLUMNS=2)
    def test_every_csv_row_is_counted(self):
        self.assertEqual(fmt.CsvFormat().create_dataset("a,b\n1,2\n").width, 2)
        with self.assertRaisesMessage(FileRefusedError, "at most 2"):
            fmt.CsvFormat().create_dataset("a,b\n1,2,3\n")

    def test_an_excel_sheet_declared_wider_is_refused(self):
        padded = _declared_width(_xlsx([("x",)]), "A1:ZZZ2")  # openpyxl would pad each row to 18,278 cells
        with self.assertRaisesMessage(FileRefusedError, "Too many columns"):
            fmt.XlsxFormat().create_dataset(padded)

    @override_settings(SUPERAPP_IMPORT_MAX_COLUMNS=2)
    def test_json_and_yaml_rows_are_counted(self):
        with self.assertRaisesMessage(FileRefusedError, "at most 2"):
            fmt.JsonFormat().create_dataset('[{"a": 1, "b": 2, "c": 3}]')
        with self.assertRaisesMessage(FileRefusedError, "at most 2"):
            fmt.YamlFormat().create_dataset("- {a: 1, b: 2, c: 3}\n")


class TextLimitTests(SimpleTestCase):
    @override_settings(SUPERAPP_IMPORT_MAX_CHARS=50_000)
    def test_a_shared_string_counts_in_every_cell(self):
        reused = _one_shared_string("y" * 1000, cells=100)
        self.assertLess(sum(part.file_size for part in zipfile.ZipFile(io.BytesIO(reused)).infolist()), 50_000)
        with self.assertRaisesMessage(FileRefusedError, "Too much text: at most 50,000 characters per import."):
            fmt.XlsxFormat().create_dataset(reused)
        within = fmt.XlsxFormat().create_dataset(_one_shared_string("y" * 1000, cells=40))
        self.assertEqual(within["name"], ["y" * 1000] * 40)

    @override_settings(SUPERAPP_IMPORT_MAX_CHARS=10)
    def test_text_files_are_counted_as_they_come(self):
        for format_class, text in (
            (fmt.CsvFormat, "name\nabcdefghij\n"),
            (fmt.JsonFormat, '[{"name": "abcdefghij"}]'),
            (fmt.YamlFormat, "- name: abcdefghij\n"),
        ):
            with self.subTest(format_class.__name__), self.assertRaisesMessage(FileRefusedError, "Too much text"):
                format_class().create_dataset(text)

    @override_settings(SUPERAPP_IMPORT_MAX_COLUMNS=0, SUPERAPP_IMPORT_MAX_CHARS="lots")
    def test_the_limits_are_checked_settings(self):
        self.assertEqual([problem.id for problem in check_import_limits()], ["admin_portal.E107"] * 2)


class ExcelEntityTests(SimpleTestCase):
    def _refused(self, parts):
        with self.assertRaisesMessage(FileRefusedError, "declares XML entities"):
            fmt.XlsxFormat().create_dataset(_with_parts(_xlsx([("x",)]), parts))

    def test_a_sheet_with_a_doctype(self):
        self._refused({SHEET_PATH: (DOCTYPE + SHEET).encode()})

    def test_any_part_whatever_its_name(self):
        self._refused({"xl/worksheets/sheet1.dat": (DOCTYPE + SHEET).encode()})

    def test_after_a_long_comment(self):
        self._refused({SHEET_PATH: ("<!--" + "c" * 70_000 + "-->" + DOCTYPE + SHEET).encode()})

    def test_in_utf_16(self):
        self._refused({SHEET_PATH: ('<?xml version="1.0" encoding="UTF-16"?>' + DOCTYPE + SHEET).encode("utf-16")})

    def test_an_ordinary_file_with_a_picture_still_imports(self):
        picture = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4
        dataset = fmt.XlsxFormat().create_dataset(_with_parts(_xlsx([("x",)]), {"xl/media/image1.png": picture}))
        self.assertEqual(dataset["name"], ["x"])


class YamlNumberTests(SimpleTestCase):
    def test_a_base_60_number_stays_text(self):
        sixties = "1" + ":0" * 100_000  # PyYAML's own loader builds this integer in quadratic time
        dataset = fmt.YamlFormat().create_dataset(f"- a: {sixties}\n  b: !!int 1:30\n")
        self.assertIsInstance(dataset[0][0], str)
        self.assertEqual(dataset[0], (sixties, "1:30"))

    def test_other_numbers_are_numbers(self):
        dataset = fmt.YamlFormat().create_dataset("- a: 42\n  b: 0x1f\n  c: -7\n  d: 1.5\n  e: '42'\n")
        self.assertEqual(dataset[0], (42, 31, -7, 1.5, "42"))
