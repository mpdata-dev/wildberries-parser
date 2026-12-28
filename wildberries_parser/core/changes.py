"""What changed since the previous run into the same file."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .market import Column, Kind, Sheet, sheet_of
from .names import AVAILABILITY, CHANGES, ID, IN_STOCK, LINK, NAME, PHOTO

# Rubles; a smaller difference is rounding
_MIN_DELTA = 1

Row = dict[str, Any]


class Status(StrEnum):
    """What happened to a product, in the order of the sheet."""

    CHEAPER = "Подешевел"
    PRICIER = "Подорожал"
    SOLD_OUT = "Закончился"
    NOT_DELIVERED = "Не доставляют"
    NOT_FOR_SALE = "Снят с продажи"
    UNAVAILABLE = "Недоступен"
    BACK = "Снова в наличии"
    NEW = "Новый"
    NEW_IN_PART = "Новый в списке"
    GONE = "Пропал"
    GONE_FROM_PART = "Выпал из списка"


_ORDER = list(Status)
_COUNTED = {
    Status.CHEAPER: "подешевели",
    Status.PRICIER: "подорожали",
    Status.SOLD_OUT: "закончились",
    Status.NOT_DELIVERED: "не доставляют",
    Status.NOT_FOR_SALE: "сняты с продажи",
    Status.UNAVAILABLE: "недоступны",
    Status.BACK: "снова в наличии",
    Status.NEW: "новые",
    Status.NEW_IN_PART: "новые в списке",
    Status.GONE: "пропали",
    Status.GONE_FROM_PART: "выпали из списка",
}
_LEFT = {
    "распродан": Status.SOLD_OUT,
    "не доставляют": Status.NOT_DELIVERED,
    "снят с продажи": Status.NOT_FOR_SALE,
}


@dataclass(frozen=True)
class Change:
    """A product that is not as it was. Both prices are of one kind, ``price_name`` says which."""

    status: Status
    row: Row
    price_name: str | None = None
    old_price: float | None = None
    new_price: float | None = None

    @property
    def delta(self) -> float | None:
        """Rubles between the two prices."""
        if self.old_price is None or self.new_price is None:
            return None
        return self.new_price - self.old_price

    @property
    def share(self) -> float | None:
        """The same as a share of the old price."""
        return self.delta / self.old_price if self.delta is not None and self.old_price else None


COLUMNS = (
    Column("Что изменилось", Kind.PLAIN, 19, lambda one: one.status),
    Column(PHOTO, Kind.PHOTO, 9, lambda one: one.row.get(PHOTO)),
    Column(ID, Kind.ID, 13, lambda one: one.row[ID]),
    Column(NAME, Kind.PLAIN, 46, lambda one: one.row.get(NAME)),
    Column("Какая цена", Kind.PLAIN, 17, lambda one: one.price_name),
    Column("Было, ₽", Kind.MONEY, 12, lambda one: one.old_price),
    Column("Стало, ₽", Kind.MONEY, 12, lambda one: one.new_price),
    Column("Разница, ₽", Kind.MONEY_CHANGE, 13, lambda one: one.delta),
    Column("Разница, %", Kind.PERCENT_CHANGE, 13, lambda one: one.share),
    Column(LINK, Kind.LINK, 46, lambda one: one.row.get(LINK)),
)


@dataclass(frozen=True)
class Comparison:
    """Changes between two runs, and the prices that only one of them has."""

    changes: list[Change]
    not_compared: dict[str, int]
    """Names of prices with the number of products where there was nothing to compare with."""

    @property
    def summary(self) -> str:
        """``подешевели: 3, пропали: 1``; that nothing changed only when all were compared."""
        counts = {
            status: len({change.row[ID] for change in self.changes if change.status is status})
            for status in _ORDER
        }
        changed = ", ".join(f"{_COUNTED[one]}: {count}" for one, count in counts.items() if count)
        if not self.not_compared:
            return changed or "цены и список товаров не изменились"
        names = ", ".join(f"{name} (товаров: {n})" for name, n in self.not_compared.items())
        return f"{changed or 'других изменений нет'}. Не с чем сравнить цену: {names}"

    @property
    def sheet(self) -> Sheet:
        """The sheet of changes; without any it says so."""
        if self.changes:
            return sheet_of(CHANGES, COLUMNS, self.changes)
        text = self.summary[0].upper() + self.summary[1:]
        return Sheet(CHANGES, COLUMNS[:1], [{COLUMNS[0].title: text}])


def has_prices(rows: Sequence[Row], prices: Mapping[str, str]) -> bool:
    """Whether there is anything to compare."""
    return any(row.get(title) is not None for row in rows for title in prices)


def compare(
    before_rows: Sequence[Row],
    rows: Sequence[Row],
    *,
    was_whole: bool,
    is_whole: bool,
    prices: Mapping[str, str],
) -> Comparison:
    """Compares each kind of price with itself; ``prices`` names the kinds by column.

    A list that is not whole ends where the reading stopped. So a product is new or gone only within
    the part that both runs have read, and it is said to have left the list, not the marketplace.
    """
    before = {str(row[ID]): row for row in before_rows}
    now = {str(row[ID]): row for row in rows}
    seen_before = len(now) if was_whole else len(before)
    seen_now = len(before) if is_whole else len(now)
    new = Status.NEW if was_whole else Status.NEW_IN_PART
    gone = Status.GONE if is_whole else Status.GONE_FROM_PART

    changes: list[Change] = []
    not_compared = dict.fromkeys(prices.values(), 0)
    for place, (one, row) in enumerate(now.items()):
        if one in before:
            changes += _changes_of(before[one], row, prices)
            for name in _one_sided(before[one], row, prices):
                not_compared[name] += 1
        elif place < seen_before:
            name, price = _first_price(row, prices)
            changes.append(Change(new, row, name, new_price=price))
    for place, (one, row) in enumerate(before.items()):
        if one not in now and place < seen_now:
            name, price = _first_price(row, prices)
            changes.append(Change(gone, row, name, old_price=price))

    return Comparison(
        _sorted(changes), {name: count for name, count in not_compared.items() if count}
    )


def _sorted(changes: list[Change]) -> list[Change]:
    """By status, the largest change first; prices of one product stay together."""
    largest: dict[tuple[Status, Any], float] = {}
    for one in changes:
        key = (one.status, one.row[ID])
        largest[key] = max(largest.get(key, 0), abs(one.share or 0))

    def place(one: Change) -> tuple[int, float]:
        return _ORDER.index(one.status), -largest[one.status, one.row[ID]]

    return sorted(changes, key=place)


def _changes_of(old: Row, new: Row, prices: Mapping[str, str]) -> list[Change]:
    """One change for each kind of price, and one more when the product left the sale or is back."""
    found = []
    status = _new_availability(old, new)
    if status:
        side = new if status is Status.BACK else old
        shown, _ = _first_price(side, prices)
        title = next((title for title, name in prices.items() if name == shown), None)
        found.append(Change(status, new, shown, old.get(title), new.get(title)))

    for title, name in prices.items():
        was, now = old.get(title), new.get(title)
        is_shown = bool(found) and found[0].price_name == name
        if was is None or now is None or is_shown or abs(now - was) < _MIN_DELTA:
            continue
        found.append(Change(Status.CHEAPER if now < was else Status.PRICIER, new, name, was, now))
    return found


def _new_availability(old: Row, new: Row) -> Status | None:
    was, now = old.get(AVAILABILITY), new.get(AVAILABILITY)
    if not was or not now or was == now:
        return None
    return Status.BACK if now == IN_STOCK else _LEFT.get(now, Status.UNAVAILABLE)


def _one_sided(old: Row, new: Row, prices: Mapping[str, str]) -> list[str]:
    """Prices of a product on sale that only one of the runs has."""
    if _new_availability(old, new):
        return []
    return [
        name
        for title, name in prices.items()
        if (old.get(title) is None) != (new.get(title) is None)
    ]


def _first_price(row: Row, prices: Mapping[str, str]) -> tuple[str | None, float | None]:
    known = ((name, row[title]) for title, name in prices.items() if row.get(title) is not None)
    return next(known, (None, None))
