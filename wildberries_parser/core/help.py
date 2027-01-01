"""The page of ``--help`` in Russian: typer writes its own words in English."""

from __future__ import annotations

from typing import Any

from typer.core import TyperCommand


class RussianCommand(TyperCommand):
    """A command whose help has Russian headings and no types of Python."""

    def format_usage(self, ctx: Any, formatter: Any) -> None:
        """The first line: how to run the program."""
        formatter.write_usage(ctx.command_path, "ЧТО [ПАРАМЕТРЫ]", prefix="Как запускать: ")

    def format_options(self, ctx: Any, formatter: Any) -> None:
        """What to collect, then the options."""
        for heading, kind in (("Что собрать", "argument"), ("Параметры", "option")):
            params = [
                one
                for one in self.get_params(ctx)
                if one.param_type_name == kind and not getattr(one, "hidden", False)
            ]
            with formatter.section(heading):
                formatter.write_dl([(_name(one), one.help or "") for one in params])

    def get_help_option(self, ctx: Any) -> Any:
        """``--help`` itself."""
        option = super().get_help_option(ctx)
        if option:
            option.help = "Показать эту справку."
        return option


def _name(param: Any) -> str:
    """``-o, --output ФАЙЛ``: the short name first."""
    if param.param_type_name == "argument":
        return param.metavar
    names = ", ".join(sorted(param.opts, key=len))
    return names if param.is_flag else f"{names} {param.metavar}"
