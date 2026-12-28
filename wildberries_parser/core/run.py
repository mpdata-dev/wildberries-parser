"""One run of the command: checks, consent, collection and the file."""

from __future__ import annotations

import json
import logging
import re
import sys
import textwrap
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import NoReturn, Protocol

import typer

from .changes import Comparison, compare, has_prices
from .collect import Collection, Progress, WaitNotice, has_key
from .market import Column, Depth, Kind, Marketplace, Sheet, Target, UsageError, plural, sheet_of
from .names import CHANGES, PHOTO, PRODUCTS
from .photos import download_photos
from .report import about_sheet, list_line, say, tell, why_empty
from .workbook import (
    SUFFIX,
    PreviousRun,
    free_path,
    prepare_path,
    read_previous,
    write_book,
)

PLACE = Column("Место", Kind.COUNT, 9, lambda _: None)
CREDITS_TO_ASK = 100
"""A run that can cost more waits for consent: it is a tenth of a free month."""
_FORBIDDEN_IN_NAMES = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_NOT_COLLECTED, _WRONG_COMMAND = 1, 2
_PROGRESS_WIDTH = 60
_LESSER = {Depth.NO_PRICES: "без-цен", Depth.LIST: "без-карточек"}


class Collect(Protocol):
    """Reads products; each package passes its own."""

    def __call__(
        self,
        marketplace: Marketplace,
        target: Target,
        limit: int | None,
        *,
        full: bool,
        progress: Progress,
    ) -> Collection: ...


@dataclass(frozen=True)
class Command:
    """What the person asked for."""

    words: Sequence[str]
    output: Path | None
    limit: int | None
    peek: bool
    yes: bool
    full: bool = False


@dataclass(frozen=True)
class Place:
    """Where to write, and what is there from the previous run of the same command."""

    path: Path
    previous: PreviousRun | None


def start(app: typer.Typer, command: str) -> NoReturn:
    """Runs the program with Russian words for a mistake in the options."""
    _utf8_when_piped()
    try:
        sys.exit(app(standalone_mode=False) or 0)
    except typer.Abort:
        typer.secho("Вы остановили программу.", fg="red", err=True)
        sys.exit(_NOT_COLLECTED)
    except _CommandLineError as error:
        typer.echo(_in_russian(error, command), err=True)
        sys.exit(_WRONG_COMMAND)


# Typer names only the errors of values; the ancestor is common to all errors of a command line
_CommandLineError: type[Exception] = typer.BadParameter.__mro__[1]


def _in_russian(error: Exception, command: str) -> str:
    name = getattr(error, "option_name", None)
    match type(error).__name__:
        case "NoArgsIsHelpError":
            return str(error)
        case "NoSuchOption":
            close = getattr(error, "possibilities", None) or []
            hint = f" Может быть, {close[0]}?" if close else ""
            text = f"Нет параметра {name}.{hint}"
        case "BadOptionUsage":
            text = f"После {name} нужно значение."
        case "BadParameter":
            param = getattr(error, "param", None)
            text = f"Не подходит значение {param.opts[0] if param else 'параметра'}."
        case _:
            text = "Команда написана с ошибкой."
    return f"{text}\nВсе параметры: {command} --help"


def _utf8_when_piped() -> None:
    """Windows gives a pipe or a file its old code page, which has no «₽» and breaks on it.

    Written by lines, the two streams keep their order in one log.
    """
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8", line_buffering=True)


def run(marketplace: Marketplace, command: Command, collect: Collect) -> None:
    """Collects what the command asks for and writes the file.

    Raises:
        typer.Exit: 1 when nothing or not everything was collected, 2 when the command is wrong or
            there is no consent to its cost.
    """
    try:
        target = marketplace.target(command.words)
        if command.peek:
            return _peek(marketplace, target, command, collect)
        limit = marketplace.limit(target, command.limit)
        place = _find_place(marketplace, target, limit, command)
        typer.echo(f"{marketplace.title}: {textwrap.shorten(target.title, 90, placeholder='…')}")
        if target.ignored:
            say(f"Фильтры из ссылки не применены: {', '.join(target.ignored)}")
        _agree_on_cost(marketplace, target, limit, command)
    except UsageError as error:
        _fail(str(error), _WRONG_COMMAND)

    read = partial(collect, marketplace, target, limit, full=command.full)
    collection = _show_progress(read)
    if not collection.products:
        _fail(why_empty(marketplace, target, collection), _NOT_COLLECTED)
    _save(marketplace, target, collection, place, full=command.full)


def _find_place(
    marketplace: Marketplace, target: Target, limit: int | None, command: Command
) -> Place:
    """The file to write to. A run that reads less than the file has gets a file of its own."""

    def look(path: Path) -> Place:
        path = prepare_path(path)
        columns, extra = _columns(marketplace), marketplace.extra_sheets
        return Place(path, read_previous(path, target.title, columns, extra))

    place = look(command.output or _default_path(marketplace, target))
    if not place.previous:
        return place

    depth = marketplace.depth(target, full=command.full)
    labels = []
    if limit and not target.product_ids and limit < len(place.previous.rows):
        labels.append(f"первые-{limit}")
    if depth < place.previous.depth:
        labels.append(_LESSER[depth])
    if not labels:
        return place
    lesser = look(place.path.with_stem("-".join([place.path.stem, *labels])))
    typer.echo(f"В {place.path} таблица полнее, она останется. Новая будет в {lesser.path}")
    return lesser


def _agree_on_cost(
    marketplace: Marketplace, target: Target, limit: int | None, command: Command
) -> None:
    """Names the most that the run can cost and asks about a large sum.

    Raises:
        UsageError: Nobody agreed.
    """
    most = marketplace.most_credits(target, limit, full=command.full)
    cost = plural(most, "кредита", "кредитов", "кредитов")
    is_whole = limit is None and not target.product_ids
    largest = f"{marketplace.most_rows:,}".replace(",", " ")
    why = f". Столько стоит самый большой магазин, {largest} товаров" if is_whole else ""
    say(f"Расход: до {cost}{why}" if most else "Расход: 0 кредитов, ключ не нужен")
    if most <= CREDITS_TO_ASK or command.yes or not has_key():
        return
    if not _is_person_here():
        raise UsageError(f"Чтобы согласиться на расход до {cost}, добавьте --yes")
    if input("  Продолжить? [д/Н] ").strip().lower() not in {"д", "да", "y", "yes"}:
        raise UsageError(
            "Ничего не потрачено. Чтобы собрать меньше, добавьте, например, --limit 30"
        )


def _is_person_here() -> bool:
    return sys.stdin.isatty()


def _show_progress[T](read: Callable[..., T]) -> T:
    is_terminal = sys.stderr.isatty()

    def progress(text: str) -> None:
        if is_terminal:
            typer.echo(f"\r  {text}…".ljust(_PROGRESS_WIDTH), nl=False, err=True)

    waits = WaitNotice(progress if is_terminal else lambda text: typer.echo(f"  {text}", err=True))
    log = logging.getLogger("mpdata")
    log.addHandler(waits)
    try:
        return read(progress=progress)
    finally:
        log.removeHandler(waits)
        if is_terminal:
            typer.echo("\r".ljust(_PROGRESS_WIDTH) + "\r", nl=False, err=True)


def _columns(marketplace: Marketplace) -> list[Column]:
    return [PLACE, *marketplace.columns]


def _products_sheet(marketplace: Marketplace, target: Target, collection: Collection) -> Sheet:
    sheet = sheet_of(PRODUCTS, _columns(marketplace), collection.products)
    if not target.product_ids:
        for place, row in enumerate(sheet.rows, 1):
            row[PLACE.title] = place
    return sheet


def _default_path(marketplace: Marketplace, target: Target) -> Path:
    stem = _FORBIDDEN_IN_NAMES.sub(" ", target.file_stem)[:60].strip(" .")
    return Path(f"{marketplace.code}-{stem}{SUFFIX}")


def _peek(marketplace: Marketplace, target: Target, command: Command, collect: Collect) -> None:
    """One product as JSON on stdout, no file."""
    collection = _show_progress(partial(collect, marketplace, target, 1, full=command.full))
    if not collection.products:
        _fail(why_empty(marketplace, target, collection), _NOT_COLLECTED)
    [row, *_] = _products_sheet(marketplace, target, collection).rows
    known = {title: value for title, value in row.items() if value is not None}
    typer.echo(json.dumps(known, ensure_ascii=False, indent=2, default=str))
    if collection.problems:
        _fail("\n".join(collection.problems), _NOT_COLLECTED)


def _save(
    marketplace: Marketplace,
    target: Target,
    collection: Collection,
    place: Place,
    *,
    full: bool,
) -> None:
    """Writes the file and tells about it. A run that broke off goes to a file of its own: the
    previous whole table stays to compare with."""
    products = _products_sheet(marketplace, target, collection)
    _add_photos(products, collection)
    path, previous = place.path, place.previous
    comparison = None
    is_aside = _is_worse(collection, previous)
    can_compare = not is_aside and has_prices(products.rows, marketplace.prices)
    if is_aside:
        path = free_path(path, "неполный")
    elif can_compare and previous and has_prices(previous.rows, marketplace.prices):
        comparison = compare(
            previous.rows,
            products.rows,
            was_whole=previous.is_whole,
            is_whole=collection.is_whole,
            prices=marketplace.prices,
        )

    price_note = marketplace.price_note(target, full=full)
    depth = marketplace.depth(target, full=full)
    compared = previous if comparison else None
    sheets = [
        products,
        *([comparison.sheet] if comparison else []),
        *collection.sheets,
        about_sheet(marketplace, target, collection, price_note, depth, compared),
    ]
    path = _write(path, sheets, comparison, marketplace)

    result = f"{plural(len(products.rows), 'товар', 'товара', 'товаров')}. Файл: {path.resolve()}"
    if collection.problems:
        typer.secho(f"Собрано не всё: {result}", fg="yellow", err=True)
        _show_error("\n".join(collection.problems))
    else:
        typer.secho(f"Готово: {result}", fg="green")
    tell(
        collection,
        list_line(marketplace, target, collection),
        price_note,
        comparison,
        previous,
        can_compare_next=can_compare and comparison is None,
    )
    if collection.problems:
        raise typer.Exit(_NOT_COLLECTED)


def _add_photos(sheet: Sheet, collection: Collection) -> None:
    """Puts photos in place of their addresses. They are free and never stop a run."""
    wanted = [row[PHOTO] for row in sheet.rows if row[PHOTO]]
    if not wanted:
        return
    photos = _show_progress(lambda progress: download_photos(wanted, progress))
    for row in sheet.rows:
        row[PHOTO] = photos.get(row[PHOTO])
    if missing := sum(one not in photos for one in wanted):
        collection.notes.append(f"Не загрузились фото: {missing}. Остальное в таблице на месте")


def _is_worse(collection: Collection, previous: PreviousRun | None) -> bool:
    """Whether the table must not take the place of the previous one."""
    if collection.failure or not previous:
        return collection.failure is not None
    is_shorter = len(collection.products) < len(previous.rows)
    return bool(collection.gaps) and not collection.is_whole and is_shorter


def _write(
    path: Path, sheets: Sequence[Sheet], comparison: Comparison | None, marketplace: Marketplace
) -> Path:
    first = CHANGES if comparison and comparison.changes else PRODUCTS
    try:
        return write_book(path, sheets, first=first, colors=marketplace.header_colors)
    except OSError as error:
        _fail(f"Не получилось записать {path}: {error.strerror or error}", _NOT_COLLECTED)


def _fail(message: str, code: int) -> NoReturn:
    _show_error(message)
    raise typer.Exit(code)


def _show_error(message: str) -> None:
    first, *rest = message.split("\n")
    typer.secho(first, fg="red", err=True)
    for line in rest:
        typer.echo(line, err=True)
