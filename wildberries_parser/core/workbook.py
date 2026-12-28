"""The Excel file: typed cells on the way out, the previous run on the way in.

Text is always written as a string, never a formula, and cut at Excel's 32,767 UTF-16 units. The
new file replaces the old one only when it is written whole.
"""

from __future__ import annotations

import math
import os
import tempfile
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import openpyxl
import xlsxwriter
from openpyxl.utils.exceptions import InvalidFileException

from .market import Column, Depth, HeaderColors, Kind, Sheet, UsageError
from .names import (
    ABOUT,
    ABOUT_DEPTH,
    ABOUT_LIST,
    ABOUT_WHAT,
    ABOUT_WHEN,
    CHANGES,
    ID,
    NAME,
    PHOTO,
    PRODUCTS,
    WHOLE_LIST,
)
from .photos import SIDE

SUFFIX = ".xlsx"
DEPTH_NAMES = {
    Depth.NO_PRICES: "без цен",
    Depth.LIST: "только список, без карточек товаров",
    Depth.CARDS: "с карточками товаров",
}
_NOT_OURS = (
    BadZipFile,
    InvalidFileException,
    KeyError,
    ValueError,
    TypeError,
    AttributeError,
)
"""What reading a file of another shape raises."""
MAX_TEXT = 32_767
# Beyond 15 digits Excel rounds the number
_MAX_DIGITS = 15
_FORMATS = {
    Kind.ID: "0",
    Kind.COUNT: "#,##0",
    Kind.MONEY: "#,##0",
    Kind.MONEY_CHANGE: "[Red]+#,##0;[Color10]-#,##0;0",
    Kind.PERCENT_CHANGE: "[Red]+0%;[Color10]-0%;0%",
    Kind.RATING: "0.0",
    Kind.DATE: "dd.mm.yyyy",
}
_MOMENT = "dd.mm.yyyy hh:mm"
_CELL = {"valign": "vcenter", "bottom": 1, "bottom_color": "#E3E7E4"}
_HEADER_HEIGHT = 36
_ROW_HEIGHT = 22
_PHOTO_ROW_HEIGHT = 51
_PHOTO_PIXELS = SIDE / 2
_PHOTO_OFFSET = 4
_MOVE_WITH_CELLS = 1
"""A photo stays with its row when the table is sorted or filtered."""
_CHANGE_COLORS = {
    "Подешевел": {"bg_color": "#DCF3E4", "font_color": "#14653A"},
    "Подорожал": {"bg_color": "#FBE3DE", "font_color": "#A5281B"},
    "Закончился": {"bg_color": "#FBE3DE", "font_color": "#A5281B"},
    "Снова": {"bg_color": "#DCF3E4", "font_color": "#14653A"},
    "Нов": {"bg_color": "#E3EBFB", "font_color": "#234B9A"},
    "Пропал": {"bg_color": "#ECEEED", "font_color": "#59635D"},
    "Выпал": {"bg_color": "#ECEEED", "font_color": "#59635D"},
}
"""By how the kind of a change starts."""


@dataclass(frozen=True)
class PreviousRun:
    """What the file already has from the same command."""

    at: datetime
    is_whole: bool
    depth: Depth
    rows: list[dict[str, Any]]


def prepare_path(path: Path) -> Path:
    """The path to write to, checked before anything is paid for.

    Raises:
        UsageError: The file cannot be written there.
    """
    if not path.suffix:
        path = path.with_name(path.name + SUFFIX)
    if path.suffix.lower() != SUFFIX:
        raise UsageError(f"Программа пишет только Excel, назовите файл так: {path.stem}{SUFFIX}")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.open("r+b").close()
        tempfile.TemporaryFile(dir=path.parent).close()
    except PermissionError as error:
        if path.is_file():
            raise UsageError(f"Файл {path} открыт в Excel. Закройте его и повторите.") from error
        raise UsageError(f"Нет права писать в папку {path.parent}.") from error
    except OSError as error:
        raise UsageError(f"Не получится записать {path}: {error.strerror or error}") from error
    return path


def read_previous(
    path: Path, what: str, columns: Sequence[Column], extra_sheets: Sequence[str]
) -> PreviousRun | None:
    """The previous run of the same command; ``None``: there is no file yet. Everything that the
    comparison relies on is checked here, before anything is paid for.

    Raises:
        UsageError: The file has something else, which writing would destroy.
    """
    if not path.exists():
        return None
    try:
        with path.open("rb") as file, closing(openpyxl.load_workbook(file, read_only=True)) as book:
            names = book.sheetnames
            about = dict(row[:2] for row in book[ABOUT].iter_rows(values_only=True))
            header, *rows = book[PRODUCTS].iter_rows(values_only=True)
        run = PreviousRun(
            at=about[ABOUT_WHEN].replace(microsecond=0),
            is_whole=about[ABOUT_LIST] == WHOLE_LIST,
            depth={name: depth for depth, name in DEPTH_NAMES.items()}[about[ABOUT_DEPTH]],
            rows=[dict(zip(header, row, strict=False)) for row in rows if any(row)],
        )
    except _NOT_OURS as error:
        raise _occupied(path, "в нём не таблица этой программы") from error

    if about.get(ABOUT_WHAT) != what:
        raise _occupied(path, f"в нём другой сбор: {about.get(ABOUT_WHAT)}")
    if theirs := set(names) - {PRODUCTS, CHANGES, ABOUT, *extra_sheets}:
        raise _occupied(path, f"в нём есть ваши листы: {', '.join(sorted(theirs))}")
    titles = {column.title for column in columns}
    if added := [one or "без названия" for one in header if one not in titles]:
        raise _occupied(
            path, f"в листе «{PRODUCTS}» есть ваши столбцы: {', '.join(map(str, added))}"
        )
    if ID not in header:
        raise _occupied(path, f"в листе «{PRODUCTS}» нет столбца «{ID}»")
    for line, row in enumerate(run.rows, 2):
        _check_row(path, line, row, columns)
    return run


def _check_row(path: Path, line: int, row: dict[str, Any], columns: Sequence[Column]) -> None:
    """A row of the person's own, such as a total, or words instead of a price stop the run."""
    if not str(row[ID] or "").isdigit():
        raise _occupied(path, f"в строке {line} вместо артикула «{row[ID] or 'пусто'}»")
    for column in columns:
        value = row.get(column.title)
        is_number = isinstance(value, int | float) and not isinstance(value, bool)
        if column.kind is Kind.MONEY and value is not None and not is_number:
            raise _occupied(path, f"в строке {line} «{column.title}» не число: {value}")


def _occupied(path: Path, why: str) -> UsageError:
    return UsageError(
        f"Файл {path} уже есть, и {why}. Чтобы ничего не стереть, укажите другой: -o имя{SUFFIX}"
    )


def free_path(path: Path, label: str) -> Path:
    """A name next to ``path`` that no file has yet: ``ozon-неполный.xlsx``, then with a number."""
    free, number = path.with_stem(f"{path.stem}-{label}"), 2
    while free.exists():
        free, number = path.with_stem(f"{path.stem}-{label}-{number}"), number + 1
    return free


def write_book(path: Path, sheets: Sequence[Sheet], *, first: str, colors: HeaderColors) -> Path:
    """Writes the sheets and opens the file on ``first``; returns where the file is.

    When the old file was opened in Excel meanwhile, the new one is put next to it.
    """
    handle, name = tempfile.mkstemp(prefix=f"{path.stem}-", suffix=SUFFIX, dir=path.parent)
    os.close(handle)
    draft = Path(name)
    try:
        with xlsxwriter.Workbook(name) as book:
            formats = _Formats(book, colors)
            for sheet in sheets:
                _write_sheet(book.add_worksheet(sheet.name), sheet, formats)
            book.get_worksheet_by_name(first).activate()
        draft.chmod(0o644)
        try:
            draft.replace(path)
        except PermissionError:
            path = free_path(path, "новый")
            draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)
    return path


class _Formats:
    """The formats of cells, one of each kind for the whole book."""

    def __init__(self, book: xlsxwriter.Workbook, colors: HeaderColors) -> None:
        self.header = book.add_format(
            {
                "bold": True,
                "text_wrap": True,
                "valign": "vcenter",
                "bg_color": colors.back,
                "font_color": colors.text,
                "bottom": 2,
                "bottom_color": colors.line,
            }
        )
        self.moment = book.add_format(_CELL | {"num_format": _MOMENT, "align": "left"})
        self.plain = book.add_format(_CELL | {"align": "left"})
        self.name = book.add_format(_CELL | {"align": "left", "text_wrap": True})
        self.of_kind = {
            kind: book.add_format(_CELL | {"num_format": one}) for kind, one in _FORMATS.items()
        }
        self.of_change = {
            word: book.add_format(look | {"bold": True}) for word, look in _CHANGE_COLORS.items()
        }


def _write_sheet(page: Any, sheet: Sheet, formats: _Formats) -> None:
    """A column without a single value is left out."""
    filled = {title for row in sheet.rows for title, value in row.items() if value is not None}
    columns = [one for one in sheet.columns if one.title in filled]
    names = [one.title for one in columns]
    page.freeze_panes(1, names.index(NAME) + 1 if NAME in names else 0)
    page.hide_gridlines(2)
    page.set_default_row(_PHOTO_ROW_HEIGHT if PHOTO in names else _ROW_HEIGHT)
    page.set_row(0, _HEADER_HEIGHT)
    for place, column in enumerate(columns):
        page.set_column(place, place, column.width)
        page.write_string(0, place, column.title, formats.header)
        for line, row in enumerate(sheet.rows, 1):
            _write_cell(page, line, place, column.kind, row[column.title], formats)
    if sheet.name == CHANGES:
        for word, look in formats.of_change.items():
            rule = {"type": "text", "criteria": "begins with", "value": word, "format": look}
            page.conditional_format(1, 0, len(sheet.rows), 0, rule)
    if sheet.name != ABOUT:
        page.autofilter(0, 0, len(sheet.rows), max(len(columns) - 1, 0))


def _write_cell(
    page: Any, line: int, place: int, kind: Kind, value: Any, formats: _Formats
) -> None:
    if value is None or value == "":
        page.write_blank(line, place, None, formats.plain)
        return
    if kind is Kind.PHOTO:
        page.write_blank(line, place, None, formats.plain)
        _put_photo(page, line, place, value)
        return
    if kind is Kind.ID and str(value).isdigit():
        value = int(value)
    if isinstance(value, datetime):
        page.write_datetime(line, place, value, formats.moment)
    elif isinstance(value, date):
        page.write_datetime(line, place, value, formats.of_kind[Kind.DATE])
    elif isinstance(value, int | float) and _fits_excel(value):
        page.write_number(line, place, value, formats.of_kind.get(kind, formats.plain))
    elif kind is Kind.LINK:
        page.write_url(line, place, value)
    else:
        page.write_string(line, place, _text(str(value)), formats.name)


def _put_photo(page: Any, line: int, place: int, photo: bytes) -> None:
    scale = _PHOTO_PIXELS / SIDE
    options = {
        "image_data": BytesIO(photo),
        "x_scale": scale,
        "y_scale": scale,
        "x_offset": _PHOTO_OFFSET,
        "y_offset": _PHOTO_OFFSET,
        "object_position": _MOVE_WITH_CELLS,
        "decorative": True,
    }
    page.insert_image(line, place, "photo.jpg", options)


def _fits_excel(number: int | float) -> bool:
    """Whether Excel holds the number exactly."""
    return math.isfinite(number) and abs(number) < 10**_MAX_DIGITS


def _text(text: str) -> str:
    """The text as Excel takes it: it counts UTF-16 units, and an emoji is two of them."""
    units = text.encode("utf-16-le", "surrogatepass")[: MAX_TEXT * 2]
    if 0xD800 <= int.from_bytes(units[-2:], "little") <= 0xDBFF:
        units = units[:-2]  # don't split a surrogate pair
    return units.decode("utf-16-le", "replace")
