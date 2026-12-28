"""Small product photos for the table. A photo that did not load leaves its cell empty."""

from __future__ import annotations

import re
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from itertools import batched
from urllib.parse import urlsplit

from PIL import Image, ImageOps

SIDE = 120
"""Twice the size in the table, for sharp screens; such a photo takes 2-5 KB of the file."""
_HOSTS = (".ozone.ru", ".wbbasket.ru", ".geobasket.ru")
_TIMEOUT_SECONDS = 5
_MAX_BYTES = 3_000_000
_AT_ONCE = 16
_QUALITY = 82


def download_photos(
    addresses: Iterable[str | None], progress: Callable[[str], None]
) -> dict[str, bytes]:
    """JPEG by the address of the photo, without those that did not load.

    When none of a group loads, the rest is not tried: the network does not let them through. After
    Ctrl+C the photos read so far are returned, for the table itself is already paid for.
    """
    wanted = list(dict.fromkeys(filter(None, addresses)))
    photos: dict[str, bytes] = {}
    pool = ThreadPoolExecutor(_AT_ONCE)
    try:
        for group in batched(wanted, _AT_ONCE):
            loaded = {
                address: photo
                for address, photo in zip(group, pool.map(_download, group), strict=True)
                if photo
            }
            if not loaded:
                break
            photos |= loaded
            progress(f"Фото: {len(photos)} из {len(wanted)}")
    except KeyboardInterrupt:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return photos


def _download(address: str) -> bytes | None:
    small = _small_copy(address)
    parts = urlsplit(small)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(_HOSTS):
        return None
    try:
        with urllib.request.urlopen(small, timeout=_TIMEOUT_SECONDS) as answer:
            return _shrink(answer.read(_MAX_BYTES))
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def _small_copy(address: str) -> str:
    """The copy about 200 pixels wide that the marketplace shows in its own lists."""
    if ".ozone.ru/" in address:
        return re.sub(r"(/multimedia[^/]*)/(?=[^/]+$)", r"\1/wc200/", address)
    return address.replace("/images/big/", "/images/c246x328/")


def _shrink(body: bytes) -> bytes:
    """A square JPEG on white: Excel does not know WebP, which both marketplaces send."""
    with Image.open(BytesIO(body)) as image:
        picture = image.convert("RGBA")
    page = Image.new("RGBA", picture.size, "white")
    page.alpha_composite(picture)
    square = ImageOps.pad(page.convert("RGB"), (SIDE, SIDE), color="white")
    out = BytesIO()
    square.save(out, "JPEG", quality=_QUALITY, optimize=True)
    return out.getvalue()
