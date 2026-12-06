"""Design tokens: colours, fonts, icons. One place to restyle the whole app."""
from __future__ import annotations

import tkinter.font as tkfont
from types import SimpleNamespace

import customtkinter as ctk

# Surfaces (deep graphite, layered)
BG = "#0E0F13"
SURFACE = "#16181F"
SURFACE_2 = "#1C1F28"
SURFACE_3 = "#252936"
BORDER = "#272B38"

# Text
TEXT = "#E8EAF0"
MUTED = "#9096A8"
FAINT = "#5F6577"

# Accent (indigo -> violet) and status colours
ACCENT = "#6366F1"
ACCENT_HOVER = "#7478F7"
VIOLET = "#8B5CF6"
SUCCESS = "#22C55E"
WARN = "#F59E0B"
DANGER = "#EF4444"
INFO = "#4C9AFF"

STATUS_COLOR = {"Pending": WARN, "Downloading": INFO, "Completed": SUCCESS, "Failed": DANGER}

RADIUS_CARD = 14
RADIUS_CTRL = 10

# Segoe Fluent Icons code points (Windows 11; falls back to Segoe MDL2 Assets)
ICONS = {
    "home": "", "download": "", "folder": "", "paste": "",
    "search": "", "close": "", "check": "", "refresh": "",
    "history": "", "play": "", "stop": "", "back": "",
    "trash": "", "warning": "", "queue": "", "add": "",
    "link": "", "video": "", "list": "", "ok": "",
}

F = SimpleNamespace()


def mix(c1: str, c2: str, t: float) -> str:
    """Blend colour c1 over c2 by t (0..1). CTk has no alpha, so tints are pre-mixed."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * t + y * (1 - t)):02x}" for x, y in zip(a, b))


def init_fonts() -> None:
    """Create shared fonts. Must run after the Tk root exists."""
    have = set(tkfont.families())

    def pick(*names: str) -> str:
        return next((n for n in names if n in have), "Segoe UI")

    ui = pick("Segoe UI Variable Text", "Segoe UI")
    disp = pick("Segoe UI Variable Display", "Segoe UI")
    icon = pick("Segoe Fluent Icons", "Segoe MDL2 Assets")
    mono = pick("Cascadia Mono", "Consolas")
    F.hero = ctk.CTkFont(family=disp, size=32, weight="bold")
    F.title = ctk.CTkFont(family=disp, size=22, weight="bold")
    F.h2 = ctk.CTkFont(family=ui, size=15, weight="bold")
    F.body = ctk.CTkFont(family=ui, size=13)
    F.body_b = ctk.CTkFont(family=ui, size=13, weight="bold")
    F.small = ctk.CTkFont(family=ui, size=11)
    F.small_b = ctk.CTkFont(family=ui, size=11, weight="bold")
    F.mono = ctk.CTkFont(family=mono, size=11)
    F.icon = ctk.CTkFont(family=icon, size=15)
    F.icon_lg = ctk.CTkFont(family=icon, size=22)
    F.icon_xl = ctk.CTkFont(family=icon, size=34)


def _patch_scrollbar_freeze() -> None:
    """Work around a CustomTkinter 6.0 UI freeze.

    CTkScrollbar._draw() finishes with canvas.update_idletasks(). It runs from inside the
    scroll callback (canvas yscrollcommand -> scrollbar.set), so Tk can re-enter idle processing
    and spin forever when a list's height sits near the viewport height (e.g. a search filter
    leaving a few rows). Skipping that call lets Tk redraw on its normal event loop instead.
    """
    original_init = ctk.CTkScrollbar.__init__
    if getattr(original_init, "_patched", False):
        return

    def patched_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self._canvas.update_idletasks = lambda: None  # instance-level override

    patched_init._patched = True  # type: ignore[attr-defined]
    ctk.CTkScrollbar.__init__ = patched_init  # type: ignore[method-assign]


def apply_global() -> None:
    ctk.set_appearance_mode("dark")
    ctk.set_widget_scaling(1.0)
    _patch_scrollbar_freeze()
