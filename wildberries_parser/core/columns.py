"""Columns that both marketplaces have."""

from __future__ import annotations

from mpdata import Product, Unknown

from .market import Column, Kind
from .names import AVAILABILITY, ID, IN_STOCK, LINK, NAME, PHOTO

_AVAILABILITY = {
    "in_stock": IN_STOCK,
    "sold_out": "распродан",
    "not_delivered": "не доставляют",
    "not_for_sale": "снят с продажи",
}
_PRECISION = {"exact": "ровно", "at_least": "не меньше", "approximate": "примерно"}


def _availability(product: Product) -> str | None:
    """A word the program does not know means that the product cannot be bought."""
    return _AVAILABILITY.get(product.availability, "недоступен") if product.availability else None


def _precision(product: Product) -> str | None:
    return _PRECISION.get(product.stock_precision) if product.stock_precision else None


def _photo(product: Product) -> str | None:
    urls = product.image_urls
    return None if isinstance(urls, Unknown) or not urls else urls[0]


PRODUCT = (
    Column(PHOTO, Kind.PHOTO, 9, _photo),
    Column(ID, Kind.ID, 13, lambda one: one.id),
    Column(NAME, Kind.PLAIN, 52, lambda one: one.title),
)
OLD_PRICE = Column("Зачёркнутая цена, ₽", Kind.MONEY, 15, lambda one: one.old_price)
PRICE_IS_FROM = Column(
    "Есть варианты с другой ценой", Kind.PLAIN, 14, lambda one: "да" if one.price_is_from else None
)
STOCK = (
    Column(AVAILABILITY, Kind.PLAIN, 14, _availability),
    Column("Остаток", Kind.COUNT, 11, lambda one: one.stock),
    Column("Точность остатка", Kind.PLAIN, 13, _precision),
)
RATING = (
    Column("Рейтинг", Kind.RATING, 11, lambda one: one.rating),
    Column("Отзывов", Kind.COUNT, 11, lambda one: one.review_count),
)
MAKERS = (
    Column("Бренд", Kind.PLAIN, 20, lambda one: one.brand.name if one.brand else None),
    Column("Продавец", Kind.PLAIN, 24, lambda one: one.seller.name if one.seller else None),
)
PAGE = Column(LINK, Kind.LINK, 50, lambda one: one.url)


def not_by_query(marketplace: str) -> Column:
    """Marks what the marketplace adds to a short list of a search though it does not fit the
    words. In other lists nothing is marked, and the column is left out."""
    return Column(
        "Не по запросу",
        Kind.PLAIN,
        22,
        lambda one: f"добавил {marketplace}" if one.matches_query is False else None,
    )
