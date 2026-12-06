"""Title cleaning and filename safety."""
from __future__ import annotations

import re

_LEADING_NUMBER = re.compile(r"^\d+[\s\.\-\):]+")
_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def clean_video_title(
    raw_title: str | None, index: int | None = None, numbered: bool = False, width: int = 2
) -> str:
    """Strip a leading '12. ' style number; optionally add a clean '01 - ' prefix."""
    original = (raw_title or "Untitled").strip() or "Untitled"
    title = _LEADING_NUMBER.sub("", original).strip() or original
    if numbered and index is not None:
        return f"{index:0{width}d} - {title}"
    return title


def sanitize_filename(name: str, max_length: int = 150) -> str:
    """Make `name` safe as a single Windows file or folder name."""
    cleaned = _ILLEGAL_CHARS.sub("_", name or "").strip().rstrip(". ")
    cleaned = cleaned[:max_length].rstrip(". ")
    if not cleaned:
        return "Untitled"
    if cleaned.split(".")[0].upper() in _RESERVED:
        cleaned = f"_{cleaned}"
    return cleaned


def escape_outtmpl(text: str) -> str:
    """Escape '%' so yt-dlp does not treat literal text as an output template field."""
    return text.replace("%", "%%")
