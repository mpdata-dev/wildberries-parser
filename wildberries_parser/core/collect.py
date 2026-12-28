"""Reads products through mpdata and says in plain Russian what went wrong."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import batched

from mpdata import ApiError, AuthenticationError, Client, Product, UnavailableError, Unknown

from .market import Marketplace, Sheet, Target, plural

KEY_VARIABLE = "MPDATA_API_KEY"
_LABEL = "utm_source=github&utm_medium=readme&utm_content"
_CARDS_AT_ONCE = 5
_OUT_OF_CREDITS = "insufficient_credits"
_UNREADABLE = "unreadable_answer"
_STOPS_CARDS = {_OUT_OF_CREDITS, _UNREADABLE}
"""After these the next cards would fail too, or be paid for and lost."""

Progress = Callable[[str], None]


@dataclass
class Collection:
    """What was read and what a person must know about it."""

    products: list[Product] = field(default_factory=list)
    is_whole: bool = False
    incomplete_reason: str | None = None
    corrected_query: str | None = None
    failure: str | None = None
    """What went wrong and may go away by itself: this table is not to be compared with."""
    gaps: list[str] = field(default_factory=list)
    """What is missing and will be next time too."""
    notes: list[str] = field(default_factory=list)
    sheets: list[Sheet] = field(default_factory=list)
    offer: str | None = None
    """What else can be had, said after everything."""
    credits_charged: int = 0
    credits_left: int | None = None

    @property
    def problems(self) -> list[str]:
        """Why not everything was collected; empty: everything was."""
        return [*filter(None, [self.failure]), *self.gaps]


def collect(
    marketplace: Marketplace, target: Target, limit: int | None, *, full: bool, progress: Progress
) -> Collection:
    """Reads the products of ``target``. What was read before an error or Ctrl+C is kept, the reason
    is in ``failure``."""
    result = Collection()
    try:
        with Client(marketplace.code) as client:
            try:
                without_card: Iterable[str] = ()
                if target.product_ids:
                    _read_products(client, marketplace, target.product_ids, result, progress)
                else:
                    _read_list(client, marketplace, target, limit, result, progress)
                    if full:
                        without_card = _add_cards(client, marketplace, result, progress)
                needs_price = marketplace.price_in_list or full or bool(target.product_ids)
                _check_prices(marketplace, result, without_card, needs_price=needs_price)
            finally:
                left = client.credits_remaining
                result.credits_left = None if isinstance(left, Unknown) else left
    except ApiError as error:
        result.failure = explain(error, marketplace, result.credits_left)
    except KeyboardInterrupt:
        result.failure = "Вы остановили сбор."
    return result


@contextmanager
def _counting_refusals(result: Collection) -> Iterator[None]:
    """Counts what a call that ended with an error has cost."""
    try:
        yield
    except ApiError as error:
        result.credits_charged += error.credits_charged
        raise


def _read_list(
    client: Client,
    marketplace: Marketplace,
    target: Target,
    limit: int | None,
    result: Collection,
    progress: Progress,
) -> None:
    most = limit or marketplace.most_rows
    ceiling = marketplace.list_credits(most)
    with _counting_refusals(result):
        found = client.search(**target.search, limit=most)
    result.corrected_query = found.corrected_query or None
    try:
        for product in found:
            result.products.append(product)
            if len(result.products) % 10 == 0:
                progress(f"Собрано {len(result.products)}")
            left = most - len(result.products)
            is_call_next = left and len(result.products) == found.returned_count
            next_call = marketplace.next_call_credits(left)
            if is_call_next and found.credits_charged + next_call > ceiling:
                break
    finally:
        result.credits_charged += found.credits_charged
    result.is_whole = found.complete
    result.incomplete_reason = found.incomplete_reason
    if result.products:
        _tell_incomplete(marketplace, target, limit, ceiling, result)
    if extra := sum(product.matches_query is False for product in result.products):
        goods = plural(extra, "товар", "товара", "товаров")
        result.notes.append(f"{goods} не по запросу: {marketplace.title} добавил от себя")


def _tell_incomplete(
    marketplace: Marketplace,
    target: Target,
    limit: int | None,
    ceiling: int,
    result: Collection,
) -> None:
    """Says why the list is not the one asked for. The first products up to ``limit`` are."""
    count = len(result.products)
    match result.incomplete_reason:
        case "failed":
            result.failure = f"{marketplace.title} отдал не все строки. Повторите команду."
        case "reordered":
            result.failure = (
                "Порядок товаров менялся во время сбора, часть могла выпасть. Повторите команду."
            )
        case _ if result.is_whole or (limit and count >= limit):
            return
        case "not_loaded" if count < marketplace.most_rows:
            result.gaps.append(
                f"Остановились на {count}: дальше вышло бы дороже обещанных {ceiling} кредитов. "
                "Нужно больше товаров: увеличьте --limit."
            )
        case _:
            result.gaps.append(
                f"{marketplace.title} показал первые {count} и дальше не показывает. "
                f"{marketplace.narrowing_advice(target)}."
            )


def _check_prices(
    marketplace: Marketplace,
    result: Collection,
    without_card: Iterable[str],
    *,
    needs_price: bool,
) -> None:
    """A product on sale without a price is a price that was not read. Those ``without_card`` are
    named already."""
    unread, hidden = [], []
    for product in result.products:
        if product.id in without_card or not _is_price_unread(product, needs_price=needs_price):
            continue
        is_hidden = isinstance(product.price, Unknown) and product.price.code == "not_shown"
        (hidden if is_hidden else unread).append(product.id)

    if hidden:
        result.gaps.append(f"{marketplace.title} не показывает цену: {_first_ids(hidden)}.")
    if unread:
        result.failure = result.failure or (
            f"Цены не прочитались у {plural(len(unread), 'товара', 'товаров', 'товаров')}: "
            f"{_first_ids(unread)}. Повторите команду."
        )


def _is_price_unread(product: Product, *, needs_price: bool) -> bool:
    if product.availability and product.availability != "in_stock":
        return False
    fields = (product.price, product.special_price, product.special_price_for)
    if any(isinstance(one, Unknown) and one.code == "failed" for one in fields):
        return True
    return not product.price and (needs_price or not product.special_price)


def _first_ids(ids: list[str]) -> str:
    return ", ".join(ids[:3]) + (f" и ещё {len(ids) - 3}" if len(ids) > 3 else "")


def _read_products(
    client: Client,
    marketplace: Marketplace,
    ids: tuple[str, ...],
    result: Collection,
    progress: Progress,
) -> None:
    missing = _read_cards(client, ids, result, progress, result.products.append)
    result.is_whole = True
    _tell_missing(missing, marketplace, "Не прочитаны цены", result)


def _add_cards(
    client: Client, marketplace: Marketplace, result: Collection, progress: Progress
) -> Iterable[str]:
    """Replaces what the list says of a product with its card. Returns the ids without a card, their
    rows stay as they were."""
    places = {product.id: place for place, product in enumerate(result.products)}

    def put(card: Product) -> None:
        place = places[card.id]
        listed = result.products[place].to_dict()
        result.products[place] = Product(listed | card.to_dict())

    missing = _read_cards(client, places, result, progress, put)
    _tell_missing(missing, marketplace, "Остались без цены для всех", result)
    return missing


def _read_cards(
    client: Client,
    ids: Iterable[str],
    result: Collection,
    progress: Progress,
    put: Callable[[Product], None],
) -> dict[str, str]:
    """Gives each card to ``put`` as soon as it is read; returns why the others were not."""
    ids = list(ids)
    missing: dict[str, str] = {}
    for done, group in enumerate(batched(ids, _CARDS_AT_ONCE)):
        with _counting_refusals(result):
            cards = client.products(group)
        result.credits_charged += cards.credits_charged
        for card in cards:
            put(card)
        missing |= cards.errors
        if stops := _STOPS_CARDS.intersection(cards.errors.values()):
            raise ApiError("", code=stops.pop())
        progress(f"Карточки: {min((done + 1) * _CARDS_AT_ONCE, len(ids))} из {len(ids)}")
    return missing


_WHY_MISSING = {
    "not_found": "нет такого товара",
    "age_restricted": "товар 18+, его карточку не показывают",
    "invalid_request": "неверный номер",
}


def _tell_missing(
    missing: dict[str, str], marketplace: Marketplace, what: str, result: Collection
) -> None:
    """Says which products have no card. A reason that may go away by itself is a failure."""
    for code in dict.fromkeys(missing.values()):
        first = _first_ids([one for one in missing if missing[one] == code])
        if code in _WHY_MISSING:
            result.gaps.append(f"{what}: {first}. Причина: {_WHY_MISSING[code]}.")
        else:
            result.failure = f"{what}: {first}. {marketplace.title} не ответил, повторите команду."


def has_key() -> bool:
    """Whether the person gave a key."""
    return bool(os.environ.get(KEY_VARIABLE, "").strip())


def key_link(command: str) -> str:
    """Where to create a key, with the label of the program."""
    return f"https://app.mpdata.dev/keys?new=1&{_LABEL}={command}"


def how_to_get_key(command: str, lead: str) -> str:
    """What the key gives, in ``lead``, and three steps to it."""
    if os.name == "nt":
        save = f'setx {KEY_VARIABLE} "ваш ключ"'
    else:
        settings = "~/.bashrc" if os.environ.get("SHELL", "").endswith("bash") else "~/.zshrc"
        save = f"echo 'export {KEY_VARIABLE}=\"ваш ключ\"' >> {settings}"
    return (
        f"{lead} ключ mpdata, это наш сервис: 1 000 кредитов в месяц бесплатно, без карты.\n"
        f"  1. Создайте ключ: {key_link(command)}\n"
        f"  2. Сохраните его насовсем: {save}\n"
        "  3. Откройте новое окно терминала и повторите команду."
    )


def explain(error: ApiError, marketplace: Marketplace, credits_left: int | None) -> str:
    """What happened and what to do."""
    if isinstance(error, AuthenticationError):
        if not has_key():
            closed = f"{marketplace.title} не показывает цены программам. Чтобы их получить, нужен"
            return how_to_get_key(marketplace.command, closed)
        return (
            f"Ключ не подошёл. Проверьте {KEY_VARIABLE} или создайте новый ключ: "
            f"{key_link(marketplace.command)}"
        )
    match error.code:
        case "insufficient_credits":
            left = "" if credits_left is None else f", осталось {credits_left}"
            need = f": нужно {error.credits_required}{left}" if error.credits_required else ""
            advice = "Уменьшите --limit. " if credits_left else ""
            return (
                f"Не хватило кредитов{need}. {advice}Когда придут новые бесплатные, видно здесь: "
                f"https://app.mpdata.dev/billing?{_LABEL}={marketplace.command}"
            )
        case "unreadable_answer":
            cost = plural(error.credits_charged, "кредит", "кредита", "кредитов")
            spent = f", но списано {cost}" if error.credits_charged else ""
            return (
                f"Ответ mpdata не удалось прочитать{spent}. Повторите команду, повтор оплачивается "
                f"заново. Если не поможет, обновите программу: uvx {marketplace.command}@latest"
            )
        case "rate_limited":
            wait = f"{error.retry_after_seconds:.0f} с" if error.retry_after_seconds else "минуту"
            return (
                f"Слишком много запросов для вашего тарифа. Подождите {wait} и повторите команду. "
                "За отказ кредиты не списаны."
            )
        case "not_found" | "filter_not_applied":
            return f"{marketplace.title} не знает такого номера. Проверьте ссылку."
        case "age_restricted":
            return "Это товар 18+, его карточку не показывают."
        case "no_answer":
            return "Нет связи с api.mpdata.dev. Проверьте интернет и повторите команду."
        case _ if isinstance(error, UnavailableError) or (error.status or 0) >= 500:
            number = (
                f" Номер запроса для поддержки: {error.request_id}." if error.request_id else ""
            )
            return (
                f"{marketplace.title} сейчас не отвечает. Повторите через несколько минут, "
                f"за сбой кредиты не списаны.{number}"
            )
        case _:
            return f"Запрос не принят: {error}"


class WaitNotice(logging.Handler):
    """Tells in Russian that the client repeats a request by itself."""

    def __init__(self, progress: Progress) -> None:
        super().__init__(logging.WARNING)
        self._progress = progress

    def emit(self, record: logging.LogRecord) -> None:
        """Turns the warning about a repeat into a line of progress.

        The client warns of other things too: they come back as errors and are told from there.
        """
        match record.args:
            case (_, UnavailableError() as error, int() | float() as seconds):
                why = "Слишком частые запросы" if error.status == 429 else "Нет ответа"
                self._progress(f"{why}, повтор через {max(seconds, 1):.0f} с")
