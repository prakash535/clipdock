"""Human-readable formatting helpers (no UI imports)."""
from __future__ import annotations


def fmt_duration(seconds: int | float | None) -> str:
    """90 -> '1:30', 3725 -> '1:02:05', None -> ''."""
    if seconds is None:
        return ""
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def fmt_speed(bytes_per_sec: float | None) -> str:
    if not bytes_per_sec:
        return ""
    if bytes_per_sec >= 1024 * 1024:
        return f"{bytes_per_sec / (1024 * 1024):.1f} MB/s"
    return f"{bytes_per_sec / 1024:.0f} KB/s"


def fmt_eta(seconds: int | None) -> str:
    return "" if seconds is None else fmt_duration(seconds)


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"
