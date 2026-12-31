"""What a run tells: on the screen and on the sheet about it."""

from __future__ import annotations

import textwrap
from datetime import datetime

import typer

from .changes import Comparison
from .collect import Collection
from .market import (
    CREDITS_TO_ASK,
    Column,
    Depth,
    Kind,
    Marketplace,
    Sheet,
    Target,
    plural,
    sheet_of,
)
from .names import (
    ABOUT,
    ABOUT_DEPTH,
    ABOUT_LIST,
    ABOUT_WHAT,
    ABOUT_WHEN,
    CHANGES,
    WHOLE_LIST,
)
from .workbook import DEPTH_NAMES, PreviousRun

_ABOUT_COLUMNS = (
    Column("Что", Kind.PLAIN, 26, lambda one: one[0]),
    Column("Значение", Kind.PLAIN, 90, lambda one: one[1]),
)


def say(text: str) -> None:
    """A detail under the headline."""
    typer.echo(textwrap.indent(text, "  "))


def about_sheet(
    marketplace: Marketplace,
    target: Target,
    collection: Collection,
    price_note: str,
    depth: Depth,
    previous: PreviousRun | None,
) -> Sheet:
    """What was collected, when, and whether it is everything."""
    count = len(collection.products)
    part = f"первые {count}" if collection.problems else f"первые {count}, дальше есть ещё"
    facts = [
        ("Площадка", marketplace.title),
        (ABOUT_WHAT, target.title),
        (ABOUT_WHEN, datetime.now().replace(microsecond=0)),
        ("Товаров", count),
        (ABOUT_LIST, WHOLE_LIST if collection.is_whole else part),
        (ABOUT_DEPTH, DEPTH_NAMES[depth]),
        ("Город", "Москва: цены, остатки и доставка для неё"),
        ("Цены", price_note),
        ("Искали по словам", collection.corrected_query),
        ("Не применили из ссылки", ", ".join(target.ignored) or None),
        *[("Собрано не всё", problem) for problem in collection.problems],
    ]
    if previous:
        facts += [("Сравнили с", previous.at), ("Пропал из списка", marketplace.gone_note)]
    facts += [("Заметка", note) for note in collection.notes]
    return sheet_of(ABOUT, _ABOUT_COLUMNS, [one for one in facts if one[1] is not None])


def list_line(
    marketplace: Marketplace, target: Target, collection: Collection, *, full: bool
) -> str | None:
    """Whether the table is the whole list; ``None``: there is nothing to add to the problems."""
    if target.product_ids or collection.problems:
        return None
    if collection.is_whole:
        return "Это весь магазин" if target.search.keys() == {"seller_ids"} else "Это весь список"
    count = len(collection.products)
    next_limit = count * 5
    most = marketplace.most_credits(target, next_limit, full=full)
    credits = plural(most, "кредита", "кредитов", "кредитов")
    cost = f", до {credits}" if most > CREDITS_TO_ASK else ""
    read = f"первые {count}" if count > 1 else "первый товар"
    return f"Это {read}, дальше есть ещё. Больше: --limit {next_limit}{cost}"


def spent_line(collection: Collection) -> str:
    """What a run has cost and what is left."""
    spent = plural(collection.credits_charged, "кредит", "кредита", "кредитов")
    left = "" if collection.credits_left is None else f", осталось {collection.credits_left}"
    return f"Потрачено: {spent}{left}"


def tell(
    collection: Collection,
    list_text: str | None,
    price_note: str,
    comparison: Comparison | None,
    previous: PreviousRun | None,
    *,
    can_compare_next: bool,
) -> None:
    """The lines under the headline."""
    lines = [list_text, price_note]
    if collection.corrected_query:
        lines.append(f"Запрос исправлен площадкой, искали «{collection.corrected_query}»")
    if comparison and previous:
        since = f"{previous.at:%d.%m.%Y %H:%M}: {comparison.summary}"
        is_changed = bool(comparison.changes)
        lines.append(
            f"Изменения с {since}. Подробно на листе «{CHANGES}»" if is_changed else f"С {since}"
        )
    lines += collection.notes
    if can_compare_next:
        lines.append(f"Повторите команду позже, и в файле появится лист «{CHANGES}»")
    if not collection.problems:
        lines.append(collection.offer)
    for line in filter(None, lines):
        say(line)


def why_empty(marketplace: Marketplace, target: Target, collection: Collection) -> str:
    """Why there is not a single product and what to do."""
    if collection.problems:
        return "\n".join(collection.problems)
    if not collection.is_whole:
        return f"{marketplace.title} не отдал ни одного товара. Повторите через несколько минут."
    if target.search.keys() == {"query"}:
        return "Ничего не нашлось. Попробуйте другие слова или короче."
    return "Здесь нет товаров. Откройте ссылку в браузере и проверьте, что они там есть."
