"""Wildberries: its links, its columns and what is read without a key."""

from __future__ import annotations

import re

from mpdata import Product

from .core import columns as shared
from .core.collect import Collection, Progress, collect, has_key, how_to_get_key
from .core.market import Column, Depth, HeaderColors, Kind, ListLink, Marketplace, Target
from .open_data import FEATURES, REVIEWS, read_open_data

_PRICE = "Цена, ₽"
_WALLET_PRICE = "Цена с WB Кошельком, ₽"


def _wallet_price(product: Product) -> float | None:
    is_for_wallet = product.special_price_for and product.special_price_for == "wb_wallet"
    return product.special_price if is_for_wallet else None


def _hours(product: Product) -> int | None:
    hours = [way.hours for way in product.delivery or [] if way.hours]
    return min(hours, default=None)


class Wildberries(Marketplace):
    """The Wildberries marketplace."""

    code = "wb"
    title = "Wildberries"
    command = "wildberries-parser"
    host = re.compile(r"(?:[\w-]+\.)?wildberries\.[a-z]{2,3}|(?:www\.)?wb\.ru")
    other_host = re.compile(r"(?:^|\.)ozon\.[a-z]{2,3}$")
    other_command = "ozon-parser"
    product_path = re.compile(r"/catalog/([1-9][0-9]*)(?:/|$)")
    list_links = (
        ListLink(re.compile(r"/seller/([1-9][0-9]*)(?:/|$)"), "seller_ids", "магазин"),
        ListLink(re.compile(r"/brands/([1-9][0-9]*)(?:-[^/]*)?(?:/|$)"), "brand_ids", "бренд"),
    )
    words_param = "search"
    link_examples = (
        "  https://www.wildberries.ru/seller/592198\n"
        "  https://www.wildberries.ru/catalog/141217830/detail.aspx\n"
        "  https://www.wildberries.ru/catalog/0/search.aspx?search=кружка"
    )
    extra_sheets = (REVIEWS, FEATURES)
    columns = (
        *shared.PRODUCT,
        Column(_PRICE, Kind.MONEY, 11, lambda one: one.price),
        Column(_WALLET_PRICE, Kind.MONEY, 18, _wallet_price),
        shared.OLD_PRICE,
        shared.PRICE_IS_FROM,
        *shared.STOCK,
        *shared.RATING,
        *shared.MAKERS,
        Column("Доставка, ч", Kind.COUNT, 10, _hours),
        Column("Реклама", Kind.PLAIN, 10, lambda one: "да" if one.sponsored else None),
        shared.not_by_query(title),
        shared.PAGE,
    )
    prices = {_PRICE: "для всех", _WALLET_PRICE: "с WB Кошельком"}
    rows_per_credit = 100
    most_rows = 6000
    price_in_list = True
    card_credits = 1
    header_colors = HeaderColors("#E8CDA6", "#24180E", "#F25C0C")
    gone_note = "WB убирает из списка и то, что распродано, и то, что снято с продажи"

    def limit(self, target: Target, asked: int | None) -> int | None:
        """A shop is read whole: 500 products of it cost about 5 credits."""
        return asked if "seller_ids" in target.search else super().limit(target, asked)

    def depth(self, target: Target, *, full: bool) -> Depth:
        """Without a key there are no prices."""
        if target.product_ids and not has_key():
            return Depth.NO_PRICES
        return super().depth(target, full=full)

    def most_credits(self, target: Target, limit: int | None, *, full: bool) -> int:
        """The card and the reviews are free without a key."""
        if target.product_ids and not has_key():
            return 0
        return super().most_credits(target, limit, full=full)

    def price_note(self, target: Target, *, full: bool) -> str:
        """Both prices are in every answer with a key."""
        if target.product_ids and not has_key():
            return "Цены и остатка в файле нет: WB закрыл их от программ"
        return "«Цена» для всех, «Цена с WB Кошельком» при оплате Кошельком"


def collect_with_open_data(
    marketplace: Marketplace,
    target: Target,
    limit: int | None,
    *,
    full: bool,
    progress: Progress,
) -> Collection:
    """As ``collect``, and for single products also what Wildberries shows without a key."""
    if not target.product_ids:
        return collect(marketplace, target, limit, full=full, progress=progress)

    progress("Читаю карточку и отзывы")
    opened = read_open_data(target.product_ids)
    if not has_key():
        return Collection(
            products=opened.products,
            is_whole=True,
            failure=opened.failure,
            gaps=opened.missing,
            notes=opened.notes,
            sheets=opened.sheets,
            offer=how_to_get_key(marketplace.command, "Цену и остаток добавит"),
        )

    result = collect(marketplace, target, limit, full=full, progress=progress)
    rows = {one.id: one for one in opened.products} | {one.id: one for one in result.products}
    result.products = [rows[one] for one in target.product_ids if one in rows]
    result.sheets = opened.sheets
    result.notes += opened.notes
    if opened.failure:
        about_reviews = f"Отзывы и характеристики собраны не все. {opened.failure}"
        result.failure = f"{result.failure}\n{about_reviews}" if result.failure else about_reviews
    return result
