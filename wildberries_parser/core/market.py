"""What a marketplace is for the program: its links, its columns and what a run costs."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import Any, ClassVar, Literal
from urllib.parse import parse_qs, urlsplit

from mpdata import Unknown

_ADDRESS = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/|$)", re.IGNORECASE)
_PRODUCT_NUMBER = re.compile(r"[1-9][0-9]{4,18}")
_TRACKING = re.compile(
    r"utm_.*|_.*|at|from|from_.*|avt[a-z]|miniapp|page|tab|sh|abt_att|origin_referer|start_page_id"
    r"|.*category_predict.*|category_was_predicted|layout_.*|targeturl",
    re.IGNORECASE,
)


_POPULAR = {("sort", "popular"), ("sorting", "score")}
"""The order of the site that stands in a link by itself."""
_ROWS_PER_CALL = 500
CREDITS_TO_ASK = 100
"""A run that can cost more waits for consent: it is a tenth of a free month."""


class Depth(IntEnum):
    """How much is read of each product: a lesser table must not replace a fuller one."""

    NO_PRICES = 0
    LIST = 1
    CARDS = 2


class UsageError(Exception):
    """The command cannot be run as it is written."""


class Kind(StrEnum):
    """How a column is written to Excel."""

    PLAIN = "plain"
    ID = "id"
    COUNT = "count"
    MONEY = "money"
    MONEY_CHANGE = "money_change"
    PERCENT_CHANGE = "percent_change"
    RATING = "rating"
    DATE = "date"
    LINK = "link"
    PHOTO = "photo"


@dataclass(frozen=True)
class Column:
    """A column of a sheet; ``value`` takes it out of a record, ``None`` leaves the cell empty."""

    title: str
    kind: Kind
    width: int
    value: Callable[[Any], Any]


@dataclass(frozen=True)
class Sheet:
    """A sheet of the file: a row is a dict of values by the title of the column."""

    name: str
    columns: Sequence[Column]
    rows: list[dict[str, Any]]


def sheet_of(name: str, columns: Sequence[Column], records: Sequence[Any]) -> Sheet:
    """A sheet with a row for each record; what was not read is an empty cell."""
    rows = [{one.title: _known(one.value(record)) for one in columns} for record in records]
    return Sheet(name, columns, rows)


def _known(value: Any) -> Any:
    return None if isinstance(value, Unknown) else value


@dataclass(frozen=True)
class Target:
    """What to collect.

    ``title`` names it for people and tells one collection from another in the file; ``search`` is
    what the search is asked by, ``product_ids`` replace it for single products; ``ignored`` are
    filters of the link that do not reach the search.
    """

    title: str
    file_stem: str
    search: dict[str, str] = field(default_factory=dict)
    product_ids: tuple[str, ...] = ()
    ignored: tuple[str, ...] = ()


@dataclass(frozen=True)
class HeaderColors:
    """How the first row of a sheet looks."""

    back: str
    text: str
    line: str


@dataclass(frozen=True)
class ListLink:
    """A page that lists products: a seller, a brand, a category."""

    path: re.Pattern[str]
    param: str
    noun: str


class Marketplace:
    """One marketplace. Each package has its own subclass."""

    code: ClassVar[Literal["ozon", "wb"]]
    title: ClassVar[str]
    command: ClassVar[str]
    host: ClassVar[re.Pattern[str]]
    other_host: ClassVar[re.Pattern[str]]
    other_command: ClassVar[str]
    """The program for links of the other marketplace."""
    product_path: ClassVar[re.Pattern[str]]
    list_links: ClassVar[Sequence[ListLink]]
    words_param: ClassVar[str]
    """The parameter of a link that has the words of a search."""
    link_examples: ClassVar[str]
    columns: ClassVar[Sequence[Column]]
    prices: ClassVar[Mapping[str, str]]
    """Columns with prices and how each is called on the sheet of changes."""
    rows_per_credit: ClassVar[int]
    """How many products a credit reads at the least."""
    most_rows: ClassVar[int]
    """How many products of one list the marketplace shows."""
    card_credits: ClassVar[int]
    price_in_list: ClassVar[bool]
    """Whether a list has the price for everyone."""
    extra_sheets: ClassVar[Sequence[str]] = ()
    """Sheets that this marketplace adds to the file."""
    header_colors: ClassVar[HeaderColors]
    gone_note: ClassVar[str]
    """What it means that a product is no longer in a list."""

    def target(self, words: Sequence[str]) -> Target:
        """What the arguments of the command ask for.

        Raises:
            UsageError: A link of another site or page, or several lists at once.
        """
        words = [word.strip() for word in words if word.strip()]
        products = [self._product_id(word) for word in words]
        if words and all(products):
            return self._products(tuple(dict.fromkeys(filter(None, products))))
        if len(words) == 1 and _ADDRESS.match(words[0]):
            return self._list_of_link(words[0])
        if any(_ADDRESS.match(word) for word in words):
            raise UsageError(
                "За один запуск: одна ссылка на список товаров или несколько ссылок на товары."
            )
        if not (query := " ".join(words)):
            raise UsageError("Напишите, что искать, или дайте ссылку.")
        return Target(f"поиск «{query}»", query, {"query": query})

    def limit(self, target: Target, asked: int | None) -> int | None:
        """How many products to read; ``None``: all there are."""
        return asked or 100

    def depth(self, target: Target, *, full: bool) -> Depth:
        """How much a run reads of each product."""
        return Depth.CARDS if full or target.product_ids else Depth.LIST

    def most_credits(self, target: Target, limit: int | None, *, full: bool) -> int:
        """The upper bound of what the run costs; the reading stops at it."""
        if target.product_ids:
            return len(target.product_ids) * self.card_credits
        rows = limit or self.most_rows
        cards = rows * self.card_credits if full else 0
        return self.list_credits(rows) + cards

    def list_credits(self, rows: int) -> int:
        """The upper bound for a list. A call reads up to 500 rows, and the pages at both its ends
        may be paid for twice."""
        return math.ceil(rows / self.rows_per_credit) + 2 * math.ceil(rows / _ROWS_PER_CALL)

    def next_call_credits(self, rows: int) -> int:
        """The most that the next call of a list with ``rows`` to go can cost."""
        return math.ceil(min(rows, _ROWS_PER_CALL) / self.rows_per_credit) + 1

    def narrowing_advice(self, target: Target) -> str:
        """What to do when the marketplace does not show the whole list."""
        if "query" in target.search:
            return "Сузьте запрос"
        return f"Чтобы увидеть остальные, добавьте к ссылке слова: ?{self.words_param}=кружка"

    def price_note(self, target: Target, *, full: bool) -> str:
        """Who pays the prices of the table."""
        raise NotImplementedError

    def _product_id(self, word: str) -> str | None:
        if _PRODUCT_NUMBER.fullmatch(word):
            return word
        if not _ADDRESS.match(word):
            return None
        parts = self._own_address(word)
        found = self.product_path.match(parts.path)
        return found[1] if found else None

    def _own_address(self, link: str) -> Any:
        parts = urlsplit(link if "://" in link else f"https://{link}")
        if self.host.fullmatch(parts.hostname or ""):
            return parts
        if self.other_host.search(parts.hostname or ""):
            advice = f"Для неё есть {self.other_command}."
        else:
            advice = f"Подойдут такие:\n{self.link_examples}"
        raise UsageError(f"Это не ссылка {self.title}: {link}\n{advice}")

    def _products(self, ids: tuple[str, ...]) -> Target:
        noun = "товар" if len(ids) == 1 else "товары"
        stem = ids[0] if len(ids) == 1 else f"{ids[0]}+{len(ids) - 1}"
        return Target(f"{noun} {', '.join(ids)}", stem, product_ids=ids)

    def _list_of_link(self, link: str) -> Target:
        parts = self._own_address(link)
        params = parse_qs(parts.query)
        words = " ".join(params.pop(self.words_param, [])).strip()
        search = {"query": words} if words else {}
        titles = [f"поиск «{words}»"] if words else []
        stems = [words] if words else []
        ignored = [
            name
            for name, values in params.items()
            if not _TRACKING.fullmatch(name) and (name, values[-1]) not in _POPULAR
        ]

        for kind in self.list_links:
            if found := kind.path.match(parts.path):
                search[kind.param] = found[1]
                titles.insert(0, f"{kind.noun} {found[1]}")
                stems.insert(0, f"{kind.noun}-{found[1]}")
                rest = parts.path[found.end() :].split("/")
                ignored += [part for part in rest if part and part != "products"]
                break

        if not search:
            raise UsageError(
                f"Не вижу в ссылке номера: {link}\nПодойдут такие:\n{self.link_examples}"
            )
        return Target(", ".join(titles), "-".join(stems), search, ignored=tuple(ignored))


def plural(number: int, one: str, few: str, many: str) -> str:
    """``5 товаров``: the number with the right form of the word."""
    last, tens = number % 10, number % 100
    if last == 1 and tens != 11:
        word = one
    elif last in (2, 3, 4) and tens not in (12, 13, 14):
        word = few
    else:
        word = many
    return f"{number} {word}"
