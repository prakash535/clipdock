"""Reusable styled widgets: cards, buttons, pills, chips, toast, themed confirm dialog."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui import theme
from ui.theme import F


def card(master, **kw) -> ctk.CTkFrame:
    opts = dict(fg_color=theme.SURFACE, corner_radius=theme.RADIUS_CARD, border_width=1, border_color=theme.BORDER)
    opts.update(kw)
    return ctk.CTkFrame(master, **opts)


def primary_btn(master, text: str, command: Callable, width: int = 120, height: int = 40, **kw) -> ctk.CTkButton:
    opts = dict(
        text=text, command=command, width=width, height=height, corner_radius=theme.RADIUS_CTRL,
        fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER, text_color="#FFFFFF",
        text_color_disabled=theme.FAINT, font=F.body_b,
    )
    opts.update(kw)
    return ctk.CTkButton(master, **opts)


def ghost_btn(master, text: str, command: Callable, width: int = 100, height: int = 36, **kw) -> ctk.CTkButton:
    opts = dict(
        text=text, command=command, width=width, height=height, corner_radius=theme.RADIUS_CTRL,
        fg_color="transparent", hover_color=theme.SURFACE_3, border_width=1, border_color=theme.BORDER,
        text_color=theme.TEXT, text_color_disabled=theme.FAINT, font=F.body,
    )
    opts.update(kw)
    return ctk.CTkButton(master, **opts)


def icon_btn(master, glyph: str, command: Callable, size: int = 34, color: str = theme.MUTED,
             hover: str = theme.SURFACE_3, **kw) -> ctk.CTkButton:
    opts = dict(
        text=theme.ICONS.get(glyph, glyph), command=command, width=size, height=size, corner_radius=8,
        fg_color="transparent", hover_color=hover, text_color=color, text_color_disabled=theme.FAINT, font=F.icon,
    )
    opts.update(kw)
    return ctk.CTkButton(master, **opts)


class Pill(ctk.CTkFrame):
    """Tinted status pill: coloured text on a pre-mixed translucent-looking background."""

    def __init__(self, master, text: str, color: str, bg: str = theme.SURFACE, **kw) -> None:
        super().__init__(master, corner_radius=11, height=22, fg_color=theme.mix(color, bg, 0.16), **kw)
        self._bg = bg
        self.label = ctk.CTkLabel(self, text=text, text_color=color, font=F.small_b)
        self.label.pack(padx=10, pady=1)

    def set(self, text: str, color: str) -> None:
        self.configure(fg_color=theme.mix(color, self._bg, 0.16))
        self.label.configure(text=text, text_color=color)


def chip(master, text: str, color: str = theme.MUTED) -> ctk.CTkFrame:
    f = ctk.CTkFrame(master, corner_radius=8, fg_color=theme.SURFACE_2, border_width=1, border_color=theme.BORDER)
    ctk.CTkLabel(f, text=text, text_color=color, font=F.small).pack(padx=9, pady=3)
    return f


def bind_hover(frame: ctk.CTkFrame, normal: str, hover: str) -> None:
    """Hover highlight for a composite row (ignores Leave events caused by entering a child)."""
    def enter(_e=None) -> None:
        frame.configure(fg_color=hover)

    def leave(_e=None) -> None:
        x, y = frame.winfo_pointerxy()
        fx, fy = frame.winfo_rootx(), frame.winfo_rooty()
        if not (fx <= x < fx + frame.winfo_width() and fy <= y < fy + frame.winfo_height()):
            frame.configure(fg_color=normal)

    frame.bind("<Enter>", enter, add="+")
    frame.bind("<Leave>", leave, add="+")


class Toast(ctk.CTkFrame):
    """Short, non-blocking message floating at the bottom of the window."""

    def __init__(self, root) -> None:
        super().__init__(root, corner_radius=12, fg_color=theme.SURFACE_3, border_width=1, border_color=theme.BORDER)
        self._icon = ctk.CTkLabel(self, text="", font=F.icon, width=20)
        self._icon.pack(side="left", padx=(14, 4), pady=10)
        self._text = ctk.CTkLabel(self, text="", font=F.body, text_color=theme.TEXT)
        self._text.pack(side="left", padx=(0, 16), pady=10)
        self._job = None

    def show(self, text: str, kind: str = "info", ms: int = 2800) -> None:
        color, glyph = {
            "success": (theme.SUCCESS, "check"), "error": (theme.DANGER, "warning"),
            "warn": (theme.WARN, "warning"), "info": (theme.INFO, "link"),
        }.get(kind, (theme.INFO, "link"))
        self._icon.configure(text=theme.ICONS[glyph], text_color=color)
        self._text.configure(text=text)
        self.place(relx=0.5, rely=1.0, y=-28, anchor="s")
        self.lift()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(ms, self.place_forget)


class AISummaryDialog(ctk.CTkToplevel):
    """Modal dialog that shows an AI-generated transcript summary."""

    def __init__(self, parent, job_name: str, app) -> None:
        super().__init__(parent, fg_color=theme.SURFACE)
        self.app = app
        self.job_name = job_name
        self.title("AI Summary")
        self.resizable(True, True)
        self.transient(parent)
        w, h = 620, 500
        self.geometry(f"{w}x{h}+{parent.winfo_rootx() + (parent.winfo_width() - w) // 2}"
                      f"+{parent.winfo_rooty() + (parent.winfo_height() - h) // 4}")
        self.minsize(480, 360)

        # Header
        hdr = ctk.CTkFrame(self, fg_color=theme.SURFACE_2, corner_radius=0)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text=f"{theme.ICONS['link']}  AI Summary", font=F.h2,
                     text_color=theme.ACCENT).pack(side="left", padx=20, pady=14)
        icon_btn(hdr, "close", self.destroy, size=30).pack(side="right", padx=12)

        ctk.CTkLabel(self, text=job_name, font=F.body, text_color=theme.MUTED,
                     wraplength=w - 48, justify="left").pack(fill="x", padx=20, pady=(12, 0))

        # Text area
        self._box = ctk.CTkTextbox(self, font=F.body, text_color=theme.TEXT,
                                   fg_color=theme.SURFACE_3, corner_radius=10,
                                   wrap="word", state="disabled")
        self._box.pack(fill="both", expand=True, padx=20, pady=12)

        # Footer
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=20, pady=(0, 16))
        self._status = ctk.CTkLabel(foot, text="", font=F.small, text_color=theme.MUTED, anchor="w")
        self._status.pack(side="left", fill="x", expand=True)
        ghost_btn(foot, "Copy", self._copy, width=80, height=34).pack(side="right")

        self.after(60, lambda: (self.grab_set(), self.focus_force()))

    def set_text(self, text: str, status: str = "") -> None:
        self._box.configure(state="normal")
        self._box.delete("1.0", "end")
        self._box.insert("1.0", text)
        self._box.configure(state="disabled")
        if status:
            self._status.configure(text=status)

    def _copy(self) -> None:
        self._box.configure(state="normal")
        text = self._box.get("1.0", "end").strip()
        self._box.configure(state="disabled")
        self.clipboard_clear()
        self.clipboard_append(text)
        self._status.configure(text="Copied!")
        self.after(2000, lambda: self._status.configure(text=""))


def confirm(parent, title: str, message: str, ok_text: str = "OK", danger: bool = False) -> bool:
    """Themed modal yes/no dialog. Returns True when confirmed."""
    result = {"ok": False}
    top = ctk.CTkToplevel(parent, fg_color=theme.SURFACE)
    top.title(title)
    top.resizable(False, False)
    top.transient(parent)
    w, h = 420, 190
    top.geometry(f"{w}x{h}+{parent.winfo_rootx() + (parent.winfo_width() - w) // 2}"
                 f"+{parent.winfo_rooty() + (parent.winfo_height() - h) // 3}")

    ctk.CTkLabel(top, text=title, font=F.h2, text_color=theme.TEXT, anchor="w").pack(fill="x", padx=24, pady=(22, 4))
    ctk.CTkLabel(top, text=message, font=F.body, text_color=theme.MUTED, anchor="w", justify="left",
                 wraplength=w - 48).pack(fill="x", padx=24)

    def close(ok: bool) -> None:
        result["ok"] = ok
        top.destroy()

    row = ctk.CTkFrame(top, fg_color="transparent")
    row.pack(side="bottom", fill="x", padx=24, pady=20)
    primary_btn(row, ok_text, lambda: close(True), width=110,
                **({"fg_color": theme.DANGER, "hover_color": "#F26060"} if danger else {})).pack(side="right")
    ghost_btn(row, "Cancel", lambda: close(False), width=90, height=40).pack(side="right", padx=(0, 10))
    top.bind("<Escape>", lambda _e: close(False))
    top.bind("<Return>", lambda _e: close(True))
    top.protocol("WM_DELETE_WINDOW", lambda: close(False))
    top.after(60, lambda: (top.grab_set(), top.focus_force()))
    parent.wait_window(top)
    return result["ok"]
