"""What Wildberries shows without a key: the card of a product and the reviews.

Prices, stock and search are closed to programs since autumn 2026.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from http import HTTPStatus
from typing import Any

import httpx2
from mpdata import Product

from .core.columns import PRODUCT
from .core.market import Column, Kind, Sheet, sheet_of

REVIEWS = "Отзывы"
FEATURES = "Характеристики"

_MEDIA_HOSTS = "https://cdn.wbbasket.ru/api/v3/upstreams"
_MEDIA = "https://{host}/vol{vol}/part{part}/{id}"
_CARD = "/info/ru/card.json"
_PHOTO = "/images/big/1.webp"
_REVIEW_HOST = "https://feedback-bt.wildberries.ru/feedback/api/v2/host"
_PAGE = "https://www.wildberries.ru/catalog/{id}/detail.aspx"
_TIMEOUT = 20
_CLOSED = {HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN, 498}
"""498 is what Wildberries answers without the token of a browser."""
_MOSCOW = timedelta(hours=3)

_, _ID, _NAME = PRODUCT
_REVIEW_COLUMNS = (
    Column(_ID.title, Kind.ID, 13, lambda one: str(one["nmId"])),
    Column("Дата", Kind.DATE, 11, lambda one: _day(one["createdDate"])),
    Column("Оценка", Kind.COUNT, 9, lambda one: one["productValuation"]),
    Column("Отзыв", Kind.PLAIN, 60, lambda one: one.get("text") or None),
    Column("Достоинства", Kind.PLAIN, 40, lambda one: one.get("pros") or None),
    Column("Недостатки", Kind.PLAIN, 40, lambda one: one.get("cons") or None),
    Column("Цвет", Kind.PLAIN, 16, lambda one: one.get("color") or None),
    Column("Размер", Kind.PLAIN, 10, lambda one: one.get("size") or None),
    Column("Ответ продавца", Kind.PLAIN, 50, lambda one: (one.get("answer") or {}).get("text")),
)
_FEATURE_COLUMNS = (
    Column(_ID.title, Kind.ID, 13, lambda one: one[0]),
    Column("Характеристика", Kind.PLAIN, 32, lambda one: one[1]),
    Column("Значение", Kind.PLAIN, 60, lambda one: one[2]),
)


class OpenDataError(Exception):
    """An open address did not answer as it used to."""


@dataclass
class OpenData:
    """Cards and reviews read without a key."""

    products: list[Product] = field(default_factory=list)
    sheets: list[Sheet] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    """Products that Wildberries does not have, a sentence for each."""
    failure: str | None = None


def read_open_data(ids: Iterable[str]) -> OpenData:
    """The cards of the products and the reviews of their families.

    What was read before a failure is kept.
    """
    result = OpenData()
    features: list[tuple[str, str, str]] = []
    families: dict[int, dict[str, Any]] = {}
    try:
        with httpx2.Client(timeout=_TIMEOUT, follow_redirects=True) as web:
            hosts = _media_hosts(web)
            for product_id in ids:
                media = _media(hosts, product_id)
                card = _get(web, media + _CARD) if media else None
                if card is None:
                    result.missing.append(f"Товара {product_id} нет на Wildberries.")
                    continue
                result.products.append(_product(product_id, card, media + _PHOTO))
                features += _features(product_id, card)

                family = card["imt_id"]
                if family not in families:
                    families[family] = _reviews(web, family)
                    result.notes.append(_reviews_note(product_id, families[family]))
                result.products[-1] = _product(product_id, card, media + _PHOTO, families[family])
    except OpenDataError as error:
        result.failure = str(error)
    except (KeyError, TypeError, ValueError):
        result.failure = "WB сменил формат данных. Обновите программу."

    reviews = [review for family in families.values() for review in family["feedbacks"] or []]
    if reviews:
        reviews.sort(key=lambda one: one["createdDate"], reverse=True)
        result.sheets.append(sheet_of(REVIEWS, _REVIEW_COLUMNS, reviews))
    if features:
        result.sheets.append(sheet_of(FEATURES, _FEATURE_COLUMNS, features))
    return result


def _get(web: httpx2.Client, url: str, params: dict[str, Any] | None = None) -> Any:
    """The JSON of an address; ``None``: there is no such page.

    Raises:
        OpenDataError: Wildberries closed the address or does not answer.
    """
    host = httpx2.URL(url).host
    try:
        answer = web.get(url, params=params)
    except httpx2.TransportError as error:
        raise OpenDataError(f"Нет ответа от {host}. Проверьте интернет и повторите.") from error
    if answer.status_code == HTTPStatus.NOT_FOUND:
        return None
    if answer.status_code in _CLOSED:
        raise OpenDataError(f"WB закрыл этот адрес: {host} (ответ {answer.status_code}).")
    if not answer.is_success:
        raise OpenDataError(f"{host} ответил ошибкой {answer.status_code}. Повторите позже.")
    try:
        return answer.json()
    except ValueError as error:
        raise OpenDataError(f"WB закрыл этот адрес: {host} (вместо данных страница).") from error


def _media_hosts(web: httpx2.Client) -> list[tuple[int, int, str]]:
    """Which host has the cards of which numbers: the first and the last volume, the host."""
    routes = _get(web, _MEDIA_HOSTS)["origin"]["mediabasket_route_map"]
    return [
        (host["vol_range_from"], host["vol_range_to"], host["host"])
        for route in routes
        if route["method"] == "range"
        for host in route["hosts"]
    ]


def _media(hosts: list[tuple[int, int, str]], product_id: str) -> str | None:
    """The folder with the card and the photos of the product."""
    number = int(product_id)
    volume = number // 100_000
    host = next((name for first, last, name in hosts if first <= volume <= last), None)
    if host is None:
        return None
    return _MEDIA.format(host=host, vol=volume, part=number // 1_000, id=number)


def _reviews(web: httpx2.Client, family: int) -> dict[str, Any]:
    """The reviews of the family. Each has one host, the others answer that there are none."""
    [host, *_] = _get(web, _REVIEW_HOST, {"imt": family})
    return _get(web, f"{host}/feedbacks/v2/{family}")


def _features(product_id: str, card: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [(product_id, one["name"], one["value"]) for one in card.get("options") or []]


def _product(
    product_id: str, card: dict[str, Any], photo: str, summary: dict[str, Any] | None = None
) -> Product:
    """The card in the shape of mpdata, so that it takes the same columns."""
    known: dict[str, Any] = {
        "id": product_id,
        "title": card.get("imt_name") or card["subj_name"],
        "url": _PAGE.format(id=product_id),
        "image_urls": [photo],
    }
    if brand := (card.get("selling") or {}).get("brand_name"):
        known["brand"] = {"name": brand}
    if summary:
        known["review_count"] = summary["feedbackCount"]
        known["rating"] = float(summary["valuation"]) or None
    return Product(known)


def _reviews_note(product_id: str, summary: dict[str, Any]) -> str:
    total, read = summary["feedbackCount"], len(summary["feedbacks"] or [])
    if not total:
        return f"Отзывов о товаре {product_id} нет"
    where = f"На листе «{REVIEWS}» отзывы о товаре {product_id}"
    if read < total:
        return f"{where}: {read} из {total}, остальные WB не показывает"
    return f"{where}: все {read}"


def _day(moment: str) -> date:
    return (datetime.fromisoformat(moment) + _MOSCOW).date()
