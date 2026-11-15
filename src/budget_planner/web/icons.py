"""Expense icons: small pictures kept in a folder next to the data files.

Safety rules: the type comes from the file's own bytes (never its name or the
browser's claim), only PNG/JPEG/GIF/WebP are accepted (SVG can carry scripts),
the size is capped, and the saved name is made here, so nothing a user types
can choose where a file goes.
"""

import os
from pathlib import Path
from uuid import uuid4

from budget_planner.storage.csv_io import ICON_NAME

MAX_ICON_BYTES = 256 * 1024
KINDS = ("png", "jpg", "gif", "webp")


def detect_kind(data: bytes) -> str | None:
    """"png", "jpg", "gif" or "webp" from the first bytes, else None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def check_upload(data: bytes) -> tuple[str | None, str | None]:
    """(kind, problem): exactly one of them is None."""
    if not data:
        return None, "that file is empty"
    if len(data) > MAX_ICON_BYTES:
        return None, f"that picture is bigger than {MAX_ICON_BYTES // 1024} KB"
    kind = detect_kind(data)
    if kind is None:
        return None, "use a PNG, JPEG, GIF or WebP picture"
    return kind, None


def is_icon_name(name: str) -> bool:
    return bool(ICON_NAME.fullmatch(name))


def save_icon(icons_dir, data: bytes, kind: str) -> str:
    """Write the picture under a new random name and return that name."""
    folder = Path(icons_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4()}.{kind}"
    temp = folder / f".{name}.tmp"
    temp.write_bytes(data)
    os.replace(temp, folder / name)
    return name


def delete_icon(icons_dir, name: str | None) -> None:
    """Remove a saved picture; a missing file or an odd name is ignored."""
    if name and is_icon_name(name):
        try:
            (Path(icons_dir) / name).unlink()
        except FileNotFoundError:
            pass
