"""Copies ``core`` from ozon-parser, where it is edited.

Run: python scripts/sync_core.py [--check] [path to ozon-parser]
"""

import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
OURS = ROOT / "wildberries_parser" / "core"


def main(args: list[str]) -> int:
    """Copies the folder, or with ``--check`` only says which files differ."""
    paths = [arg for arg in args if arg != "--check"]
    theirs = Path(paths[0] if paths else ROOT.parent / "ozon-parser") / "ozon_parser" / "core"
    if not theirs.is_dir():
        print(f"Нет папки {theirs}: укажите, где лежит ozon-parser")
        return 2
    if "--check" not in args:
        shutil.rmtree(OURS, ignore_errors=True)
        shutil.copytree(theirs, OURS, ignore=shutil.ignore_patterns("__pycache__"))
        return 0

    names = {path.name for folder in (theirs, OURS) for path in folder.glob("*.py")}
    _, different, missing = filecmp.cmpfiles(theirs, OURS, sorted(names), shallow=False)
    if different or missing:
        print(f"Отличаются от ozon-parser: {', '.join(different + missing)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
