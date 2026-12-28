"""The command ``wildberries-parser``."""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from .core.collect import how_to_get_key
from .core.help import RussianCommand
from .core.run import Command, run, start
from .wildberries import Wildberries, collect_with_open_data

_WILDBERRIES = Wildberries()
_EPILOG = f"""\b
Примеры:
  wildberries-parser https://www.wildberries.ru/seller/592198 -o magazin.xlsx
  wildberries-parser https://www.wildberries.ru/catalog/141217830/detail.aspx
  wildberries-parser "кружка керамическая" --limit 300

\b
Код выхода: 0 всё собрано, 1 собрано не всё или ничего, 2 ошибка в команде.

\b
Карточку и отзывы программа читает без ключа.
{how_to_get_key(_WILDBERRIES.command, "Для цен, магазина и поиска нужен")}
"""

app = typer.Typer(add_completion=False, rich_markup_mode=None, pretty_exceptions_enable=False)


def _show_version(is_asked: bool) -> None:
    if is_asked:
        typer.echo(version(_WILDBERRIES.command))
        raise typer.Exit


@app.command(cls=RussianCommand, no_args_is_help=True, epilog=_EPILOG)
def main(
    what: Annotated[
        list[str],
        typer.Argument(
            metavar="ЧТО",
            show_default=False,
            help="Ссылка на магазин или бренд, одна или несколько ссылок на товары либо слова для "
            "поиска.",
        ),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            metavar="ФАЙЛ",
            help="Куда записать. Без него имя составится из запроса. Если файл уже есть от такой "
            "же команды, в нём появится лист «Изменения».",
        ),
    ] = None,
    limit: Annotated[
        int | None,
        typer.Option(
            "--limit",
            "-n",
            min=1,
            metavar="ЧИСЛО",
            help="Сколько товаров собрать. Обычно магазин целиком, из поиска и бренда 100. "
            "Одного кредита хватает примерно на 100 товаров.",
        ),
    ] = None,
    peek: Annotated[
        bool,
        typer.Option("--peek", help="Показать один товар на экране и ничего не записывать."),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Не спрашивать согласия на расход больше 100 кредитов."),
    ] = False,
    _version: Annotated[
        bool,
        typer.Option(
            "--version", "-V", callback=_show_version, is_eager=True, help="Показать версию."
        ),
    ] = False,
) -> None:
    """Магазин Wildberries в Excel: цены, остатки, рейтинг, отзывы и ссылки."""
    run(_WILDBERRIES, Command(what, output, limit, peek, yes), collect_with_open_data)


def cli() -> NoReturn:
    """The entry point of the package."""
    start(app, _WILDBERRIES.command)
