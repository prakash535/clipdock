"""Tiny animation helpers built on Tk's after(); each tween is short and non-blocking."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui import theme


def ease_out(t: float) -> float:
    return 1 - (1 - t) ** 3


def tween(widget, ms: int, step: Callable[[float], None], done: Callable[[], None] | None = None) -> None:
    """Call step(eased 0..1) about every 16 ms for `ms` milliseconds."""
    frames = max(1, ms // 16)

    def run(i: int) -> None:
        try:
            step(ease_out(i / frames))
        except Exception:  # widget destroyed mid-animation
            return
        if i < frames:
            widget.after(16, run, i + 1)
        elif done:
            done()

    run(0)


class Spinner(ctk.CTkLabel):
    """Braille spinner. Cheap: one text update every 80 ms while running."""

    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, master, color: str = theme.ACCENT, **kw) -> None:
        super().__init__(master, text="", text_color=color, font=theme.F.icon_lg, width=24, **kw)
        self._i = 0
        self._on = False

    def start(self) -> None:
        if not self._on:
            self._on = True
            self._spin()

    def stop(self) -> None:
        self._on = False
        self.configure(text="")

    def _spin(self) -> None:
        if not self._on:
            return
        self._i = (self._i + 1) % len(self.FRAMES)
        try:
            self.configure(text=self.FRAMES[self._i])
        except Exception:
            return
        self.after(80, self._spin)
