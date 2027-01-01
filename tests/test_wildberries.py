from functools import partial
from pathlib import Path

import httpx2
import openpyxl
import pytest
from conftest import cards, listing, problem
from typer.testing import CliRunner

from wildberries_parser import open_data
from wildberries_parser.cli import app
from wildberries_parser.core.market import UsageError
from wildberries_parser.wildberries import Wildberries

CARD = "https://www.wildberries.ru/catalog/141217830/detail.aspx"
SHOP = "https://www.wildberries.ru/seller/592198"


def product(number, price=634, **fields):
    return {
        "id": str(number),
        "title": f"Кружка {number}",
        "url": f"https://www.wildberries.ru/catalog/{number}/detail.aspx",
        "availability": "in_stock",
        "price": price,
        "special_price": price - 20,
        "special_price_for": "wb_wallet",
        "stock": 40,
        "stock_precision": "at_least",
        "seller": {"id": "592198", "name": "Rabbits Pause", "rating": 4.9},
    } | fields


def run(*args):
    return CliRunner().invoke(app, list(args))


def rows(name, sheet="Товары"):
    header, *lines = openpyxl.load_workbook(name)[sheet].iter_rows(values_only=True)
    return [dict(zip(header, line, strict=True)) for line in lines]


@pytest.fixture
def site(monkeypatch):
    """Open addresses of Wildberries: answers by the start of the address, changed by a test."""
    review = {
        "nmId": 141217830,
        "createdDate": "2026-12-27T22:30:00Z",
        "productValuation": 2,
        "text": "Отклеилась подошва",
        "answer": {"text": "Жаль"},
    }
    routes = {
        "method": "range",
        "hosts": [_volumes(0, 143, "basket-01"), _volumes(144, 9999, "b-2")],
    }
    answers = {
        "https://cdn.wbbasket.ru/api/v3/upstreams": {"origin": {"mediabasket_route_map": [routes]}},
        "https://b-2/vol1412/part141217/141217830/info/ru/card.json": {
            "imt_id": 181851928,
            "imt_name": "Кроссовки",
            "options": [{"name": "Цвет", "value": "серый"}],
            "selling": {"brand_name": "Nike"},
        },
        "https://feedback-bt.wildberries.ru/": ["https://reviews-01"],
        "https://reviews-01/feedbacks/v2/181851928": {
            "feedbackCount": 6117,
            "valuation": "4.6",
            "feedbacks": [review],
        },
    }

    def answer(request):
        for start, body in answers.items():
            if str(request.url).startswith(start):
                return (
                    httpx2.Response(body)
                    if isinstance(body, int)
                    else httpx2.Response(200, json=body)
                )
        return httpx2.Response(404)

    client = partial(httpx2.Client, transport=httpx2.MockTransport(answer))
    monkeypatch.setattr(open_data.httpx2, "Client", client)
    return answers


def _volumes(first, last, host):
    return {"vol_range_from": first, "vol_range_to": last, "host": host}


@pytest.mark.parametrize(
    ("link", "search", "product_ids"),
    [
        (SHOP, {"seller_ids": "592198"}, ()),
        ("wildberries.ru/seller/592198?sort=popular&page=1", {"seller_ids": "592198"}, ()),
        ("https://www.wildberries.ru/brands/312164862-rabbits", {"brand_ids": "312164862"}, ()),
        ("https://www.wildberries.ru/catalog/0/search.aspx?search=чай", {"query": "чай"}, ()),
        (CARD, {}, ("141217830",)),
        ("https://global.wildberries.ru/catalog/141217830/detail.aspx?size=1", {}, ("141217830",)),
        ("141217830", {}, ("141217830",)),
    ],
)
def test_target(link, search, product_ids):
    target = Wildberries().target([link])
    assert (target.search, target.product_ids, target.ignored) == (search, product_ids, ())


@pytest.mark.parametrize(
    "link",
    ["https://www.wildberries.ru/catalog/obuv/zhenskaya", "https://www.wildberries.ru/brands/nike"],
)
def test_a_link_without_a_number(link):
    with pytest.raises(UsageError, match="Не вижу в ссылке номера"):
        Wildberries().target([link])


def test_a_shop_is_read_whole_with_both_prices(api):
    api.will_answer(
        listing(product(261715291), reason="not_loaded", cursor="next"),
        listing(product(637519274, sponsored=True)),
    )
    result = run(SHOP, "-o", "magazin.xlsx")
    assert result.exit_code == 0, result.output
    assert "Это весь магазин" in result.output
    first, second = rows("magazin.xlsx")
    assert (first["Цена, ₽"], first["Цена с WB Кошельком, ₽"]) == (634, 614)
    assert (first["Продавец"], first["Точность остатка"]) == ("Rabbits Pause", "не меньше")
    assert (first["Реклама"], second["Реклама"]) == (None, "да")
    assert {params["seller_ids"] for _, params in api.asked if "seller_ids" in params} == {"592198"}


def test_products_that_wildberries_added_itself_are_marked(api):
    found = product(261715291, matches_query=True)
    api.will_answer(listing(found, product(637519274, matches_query=False)))
    result = run("кружка", "-o", "poisk.xlsx")
    assert "1 товар не по запросу" in result.output
    marks = [one["Не по запросу"] for one in rows("poisk.xlsx")]
    assert marks == [None, "добавил Wildberries"]
    assert list(rows("poisk.xlsx")[0])[-2:] == ["Не по запросу", "Ссылка"], "as in ozon-parser"

    api.will_answer(listing(product(261715291)))
    run(SHOP, "-o", "magazin.xlsx")
    assert "Не по запросу" not in rows("magazin.xlsx")[0]


def test_second_run_of_a_shop_shows_what_is_gone(api):
    api.will_answer(listing(product(261715291, 634), product(637519274, 975)))
    run(SHOP, "-o", "magazin.xlsx")
    api.will_answer(listing(product(261715291, 600)))
    result = run(SHOP, "-o", "magazin.xlsx")
    assert "подешевели: 1, пропали: 1" in result.output, "a product counts once for all its prices"
    changes = rows("magazin.xlsx", "Изменения")
    assert [(one["Что изменилось"], one["Какая цена"]) for one in changes] == [
        ("Подешевел", "для всех"),
        ("Подешевел", "с WB Кошельком"),
        ("Пропал", "для всех"),
    ]


def test_card_and_reviews_without_a_key(api, site, monkeypatch):
    monkeypatch.delenv("MPDATA_API_KEY")
    result = run(CARD, "-o", "card.xlsx")
    assert result.exit_code == 0, result.output
    assert not api.asked
    assert "На листе «Отзывы» отзывы о товаре 141217830: 1 из 6117" in result.output
    assert "Цену и остаток добавит ключ" in result.output
    [row] = rows("card.xlsx")
    assert (row["Название"], row["Бренд"], row["Рейтинг"]) == ("Кроссовки", "Nike", 4.6)
    [review] = rows("card.xlsx", "Отзывы")
    assert (review["Отзыв"], review["Ответ продавца"]) == ("Отклеилась подошва", "Жаль")
    assert f"{review['Дата']:%d.%m.%Y}" == "28.12.2026", "the day of Moscow"
    assert rows("card.xlsx", "Характеристики")[0]["Значение"] == "серый"


def test_a_card_without_a_key_has_a_photo(site):
    [product] = open_data.read_open_data(["141217830"]).products

    assert product.image_urls == ["https://b-2/vol1412/part141217/141217830/images/big/1.webp"]


def test_a_second_run_without_prices_does_not_say_that_nothing_changed(api, site, monkeypatch):
    monkeypatch.delenv("MPDATA_API_KEY")
    run(CARD, "-o", "card.xlsx")
    result = run(CARD, "-o", "card.xlsx")
    assert "не изменилось" not in result.output
    assert "Изменения" not in openpyxl.load_workbook("card.xlsx").sheetnames


@pytest.mark.parametrize(
    ("address", "status", "text"),
    [
        ("https://cdn.wbbasket.ru/api/v3/upstreams", 403, "WB закрыл этот адрес: cdn.wbbasket.ru"),
        (
            "https://b-2/vol1412/part141217/141217830/info/ru/card.json",
            498,
            "WB закрыл этот адрес: b-2",
        ),
        ("https://b-2/vol1412/part141217/141217830/info/ru/card.json", 404, "нет на Wildberries"),
        ("https://cdn.wbbasket.ru/api/v3/upstreams", 503, "ответил ошибкой 503"),
    ],
)
def test_nothing_without_a_key_is_a_failure(api, site, monkeypatch, address, status, text):
    monkeypatch.delenv("MPDATA_API_KEY")
    site[address] = status
    result = run(CARD, "-o", "card.xlsx")
    assert result.exit_code == 1
    assert text in result.output
    assert not Path("card.xlsx").exists()


def test_closed_reviews_do_not_lose_the_card(api, site, monkeypatch):
    site["https://reviews-01/feedbacks/v2/181851928"] = 403
    api.will_answer(cards(product(141217830)))
    with_key = run(CARD, "-o", "key.xlsx")
    assert with_key.exit_code == 1
    assert "Собрано не всё" in with_key.output and "Готово" not in with_key.output
    assert "WB закрыл этот адрес: reviews-01" in with_key.output
    assert rows("key-неполный.xlsx")[0]["Цена, ₽"] == 634

    monkeypatch.delenv("MPDATA_API_KEY")
    without = run(CARD, "-o", "card.xlsx")
    assert without.exit_code == 1
    assert rows("card-неполный.xlsx")[0]["Название"] == "Кроссовки"


def test_reviews_stay_when_credits_ran_out(api, site):
    api.will_answer(problem(402, "insufficient_credits"))
    result = run(CARD, "-o", "card.xlsx")
    assert result.exit_code == 1
    assert "Не хватает кредитов. Докупить: https://app.mpdata.dev/billing?" in result.output
    assert len(rows("card-неполный.xlsx", "Отзывы")) == 1


def test_another_shape_of_an_open_answer_is_named(api, site, monkeypatch):
    monkeypatch.delenv("MPDATA_API_KEY")
    site["https://cdn.wbbasket.ru/api/v3/upstreams"] = {"recommend": {}}
    result = run(CARD)
    assert result.exit_code == 1
    assert "WB сменил формат данных" in result.output


def test_a_change_of_the_wallet_price_alone_is_seen(api):
    api.will_answer(listing(product(261715291, special_price=614)))
    run(SHOP, "-o", "magazin.xlsx")
    api.will_answer(listing(product(261715291, special_price=500)))
    result = run(SHOP, "-o", "magazin.xlsx")
    assert "не изменились" not in result.output
    [change] = rows("magazin.xlsx", "Изменения")
    assert (change["Какая цена"], change["Было, ₽"], change["Стало, ₽"]) == (
        "с WB Кошельком",
        614,
        500,
    )


@pytest.mark.parametrize("field", ["price", "special_price"])
def test_an_unread_price_is_named(api, field):
    unread = product(261715291)
    del unread[field]
    unread["unknown"] = {field: "failed"}
    api.will_answer(listing(unread, product(637519274)))
    result = run(SHOP, "-o", "magazin.xlsx")
    assert result.exit_code == 1
    assert "Цены не прочитались у 1 товара: 261715291" in result.output
    assert "Готово" not in result.output
    assert len(rows("magazin-неполный.xlsx")) == 2


def test_a_shop_whose_order_changed_is_not_ready(api):
    api.will_answer(listing(product(261715291), reason="reordered"))
    result = run(SHOP, "-o", "magazin.xlsx")
    assert result.exit_code == 1
    assert "Собрано не всё" in result.output and "Готово" not in result.output


def test_a_shop_that_is_not_shown_whole(api):
    api.will_answer(listing(product(261715291), reason="not_shown"))
    result = run(SHOP, "-o", "magazin.xlsx")
    assert result.exit_code == 1
    assert "добавьте к ссылке слова: ?search=" in result.output
    assert len(rows("magazin.xlsx")) == 1, "it will be the same next time, so runs are compared"


class Marketplace:
    """Lists ``total`` products by pages of ``size`` and charges for each page that is touched."""

    def __init__(self, total, size):
        self.total, self.size, self.charged = total, size, 0

    def __call__(self, params):
        start = int(params.get("cursor", 0))
        pages = -(-int(params["limit"]) // 100) + (start % self.size > 0)
        first = start // self.size
        end = min(start + int(params["limit"]), (first + pages) * self.size, self.total)
        charged = -(-end // self.size) - first
        self.charged += charged
        is_end = end == self.total
        rest = {} if is_end else {"reason": "not_loaded", "cursor": str(end)}
        numbers = range(100_000 + start, 100_000 + end)
        return listing(*[product(one) for one in numbers], charged=charged, **rest)


@pytest.mark.parametrize("size", [94, 97, 99, 100])
@pytest.mark.parametrize("total", [40, 500, 2300])
def test_a_shop_of_any_size_is_read_whole(api, total, size):
    shop = Marketplace(total, size)
    api.will_answer(shop)
    result = run(SHOP, "-o", "magazin.xlsx")
    assert result.exit_code == 0, result.output
    assert len(rows("magazin.xlsx")) == total
    assert api.asked[0][1]["limit"] == "500"
    assert shop.charged <= -(-total // 100) + 2 * -(-total // 500), "pages are not paid for twice"


@pytest.mark.parametrize("old_option", [[], ["--yes"], ["-y"]])
def test_a_large_run_starts_at_once_and_goes_to_the_end(api, old_option):
    # Short pages: the shop costs more than three thousand products usually do
    api.will_answer(Marketplace(5000, 20))
    result = run(SHOP, "--limit", "3000", "-o", "magazin.xlsx", *old_option)
    assert result.exit_code == 0, result.output
    assert "кредит" not in result.output and "?" not in result.output
    assert len(rows("magazin.xlsx")) == 3000


def test_a_shorter_run_does_not_replace_the_shop(api):
    api.will_answer(listing(product(261715291), product(637519274)))
    run(SHOP, "-o", "magazin.xlsx")
    whole = Path("magazin.xlsx").read_bytes()
    api.will_answer(listing(product(261715291), reason="not_loaded", cursor="next"))
    run(SHOP, "--limit", "1", "-o", "magazin.xlsx")
    assert Path("magazin.xlsx").read_bytes() == whole
    assert len(rows("magazin-первые-1.xlsx")) == 1


def test_a_run_without_a_key_does_not_replace_the_prices(api, site, monkeypatch):
    api.will_answer(cards(product(141217830)))
    assert run(CARD, "-o", "card.xlsx").exit_code == 0
    monkeypatch.delenv("MPDATA_API_KEY")
    run(CARD, "-o", "card.xlsx")
    assert rows("card.xlsx")[0]["Цена, ₽"] == 634
    assert "Цена, ₽" not in rows("card-без-цен.xlsx")[0]


@pytest.mark.parametrize(
    ("change", "text"),
    [
        (lambda sheet: sheet.delete_cols(2), "нет столбца «Артикул»"),
        (lambda sheet: sheet.cell(2, 4, "634 руб"), "«Цена, ₽» не число: 634 руб"),
        (lambda sheet: sheet.append([None, "Итого", None, 3170]), "вместо артикула «Итого»"),
    ],
)
def test_an_edited_table_is_checked_before_a_credit_is_spent(api, change, text):
    api.will_answer(listing(product(261715291)))
    run(SHOP, "-o", "magazin.xlsx")
    book = openpyxl.load_workbook("magazin.xlsx")
    change(book["Товары"])
    book.save("magazin.xlsx")
    asked = len(api.asked)
    result = run(SHOP, "-o", "magazin.xlsx")
    assert result.exit_code == 2
    assert text in result.output
    assert len(api.asked) == asked


def test_the_key_is_kept_for_the_next_day():
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    for command in (
        'setx MPDATA_API_KEY "ваш ключ"',
        "echo 'export MPDATA_API_KEY=\"ваш ключ\"' >> ~/.zshrc",
        "echo 'export MPDATA_API_KEY=\"ваш ключ\"' >> ~/.bashrc",
    ):
        assert command in readme


def test_peek_reads_only_the_first_of_the_products(api, site):
    api.will_answer(cards(product(10001)))
    result = run(*[str(number) for number in range(10001, 10102)], "--peek")
    assert result.exit_code == 0, result.output
    [(path, params)] = api.asked
    assert "10001" in f"{path} {params}" and "10002" not in f"{path} {params}"
