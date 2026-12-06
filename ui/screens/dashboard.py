"""Home screen: URL input, destination folder, recent downloads."""
from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from ui import theme
from ui.anim import Spinner
from ui.theme import F
from ui.thumbs import make_logo
from ui.widgets import bind_hover, card, ghost_btn, icon_btn, primary_btn

if TYPE_CHECKING:
    from ui.app import App

MAX_WIDTH = 760


class _EntryText:
    """tk.StringVar-like get/set on a CTkEntry (a textvariable would disable its placeholder)."""

    def __init__(self, entry: ctk.CTkEntry) -> None:
        self.entry = entry

    def get(self) -> str:
        return self.entry.get()

    def set(self, value: str) -> None:
        self.entry.delete(0, "end")
        if value:
            self.entry.insert(0, value)


class DashboardScreen(ctk.CTkFrame):
    def __init__(self, master, app: "App") -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self._build()
        self.bind("<Configure>", self._on_resize)

    # -- layout --------------------------------------------------------
    def _build(self) -> None:
        self.col = ctk.CTkFrame(self, fg_color="transparent")
        self.col.grid(row=0, column=0, sticky="ew", padx=48, pady=(34, 0))
        col = self.col

        self._logo = ctk.CTkImage(make_logo(112), size=(56, 56))
        ctk.CTkLabel(col, text="", image=self._logo).pack(pady=(0, 14))
        ctk.CTkLabel(col, text="Download anything, beautifully", font=F.hero, text_color=theme.TEXT).pack()
        ctk.CTkLabel(col, text="Paste a YouTube video or playlist link, pick a quality, and let it run.",
                     font=F.body, text_color=theme.MUTED).pack(pady=(6, 22))

        # URL bar
        bar = card(col, fg_color=theme.SURFACE, corner_radius=16)
        bar.pack(fill="x")
        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=10, pady=10)
        self.entry = ctk.CTkEntry(
            inner, height=46, corner_radius=11, border_width=1,
            border_color=theme.BORDER, fg_color=theme.SURFACE_2, text_color=theme.TEXT, font=F.body,
            placeholder_text="https://www.youtube.com/watch?v=…  or a playlist link",
            placeholder_text_color=theme.FAINT,
        )
        self.entry.pack(side="left", fill="x", expand=True)
        self.url_var = _EntryText(self.entry)
        self.entry.bind("<Return>", lambda _e: self.inspect())
        self.entry.bind("<FocusIn>", lambda _e: self.entry.configure(border_color=theme.ACCENT))
        self.entry.bind("<FocusOut>", lambda _e: self.entry.configure(border_color=theme.BORDER))
        icon_btn(inner, "paste", self.paste, size=46, color=theme.MUTED, fg_color=theme.SURFACE_2,
                 border_width=1, border_color=theme.BORDER, corner_radius=11).pack(side="left", padx=(8, 0))
        self.inspect_btn = primary_btn(inner, "Inspect", self.inspect, width=104, height=46, corner_radius=11)
        self.inspect_btn.pack(side="left", padx=(8, 0))

        # status line (spinner / error)
        status = ctk.CTkFrame(col, fg_color="transparent", height=28)
        status.pack(fill="x", pady=(8, 0))
        self.spinner = Spinner(status)
        self.spinner.pack(side="left", padx=(6, 0))
        self.status = ctk.CTkLabel(status, text="", font=F.body, text_color=theme.MUTED, anchor="w", justify="left")
        self.status.pack(side="left", padx=(4, 0), fill="x", expand=True)

        # destination
        dest = ctk.CTkFrame(col, fg_color="transparent")
        dest.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(dest, text=theme.ICONS["folder"], font=F.icon, text_color=theme.MUTED).pack(side="left", padx=(6, 8))
        ctk.CTkLabel(dest, text="Save to", font=F.small, text_color=theme.FAINT).pack(side="left")
        self.dest_label = ctk.CTkLabel(dest, text="", font=F.body, text_color=theme.TEXT, anchor="w")
        self.dest_label.pack(side="left", padx=(8, 0), fill="x", expand=True)
        ghost_btn(dest, "Change", self.app.choose_folder, width=80, height=30).pack(side="right")
        ghost_btn(dest, "Open", self.app.open_folder, width=64, height=30).pack(side="right", padx=(0, 8))

        # history
        head = ctk.CTkFrame(col, fg_color="transparent")
        head.pack(fill="x", pady=(26, 8))
        ctk.CTkLabel(head, text=theme.ICONS["history"], font=F.icon, text_color=theme.MUTED).pack(side="left", padx=(6, 8))
        ctk.CTkLabel(head, text="Recent downloads", font=F.h2, text_color=theme.TEXT).pack(side="left")
        self.clear_btn = ghost_btn(head, "Clear", self.app.clear_history, width=64, height=28)
        self.clear_btn.pack(side="right")

        self.history_box = ctk.CTkFrame(col, fg_color="transparent")
        self.history_box.pack(fill="x")

        ctk.CTkLabel(col, text="Ctrl+V paste  ·  Enter inspect  ·  Ctrl+2 queue  ·  Ctrl+O open folder",
                     font=F.small, text_color=theme.FAINT).pack(pady=(18, 10))

    def _on_resize(self, e) -> None:
        pad = max(24, (e.width - MAX_WIDTH) // 2)
        self.col.grid_configure(padx=pad)

    # -- behaviour -----------------------------------------------------
    def on_show(self) -> None:
        self.dest_label.configure(text=self.app.out_dir)
        self.refresh_history()
        if not self.busy:
            self.entry.focus_set()

    @property
    def busy(self) -> bool:
        return str(self.inspect_btn.cget("state")) == "disabled"

    def paste(self) -> None:
        try:
            text = self.app.clipboard_get().strip()
        except tk.TclError:
            self.app.toast("Clipboard is empty", "warn")
            return
        self.url_var.set(text)
        self.entry.focus_set()
        if text.startswith(("http://", "https://")):
            self.inspect()

    def inspect(self) -> None:
        url = self.url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            self.set_error("That doesn't look like a link. Paste a full http(s):// YouTube URL.")
            return
        self.set_loading(True)
        self.app.inspect(url)

    def set_loading(self, on: bool, text: str = "Reading link and detecting resolutions…") -> None:
        self.inspect_btn.configure(state="disabled" if on else "normal", text="Inspecting" if on else "Inspect")
        self.entry.configure(state="disabled" if on else "normal")
        if on:
            self.spinner.start()
            self.status.configure(text=text, text_color=theme.MUTED)
        else:
            self.spinner.stop()
            self.status.configure(text="")

    def set_error(self, message: str) -> None:
        self.set_loading(False)
        self.status.configure(text=f"{theme.ICONS['warning']}  {message}", text_color=theme.DANGER, font=F.body)

    def refresh_history(self) -> None:
        for w in self.history_box.winfo_children():
            w.destroy()
        items = self.app.store.history[:6]
        self.clear_btn.configure(state="normal" if items else "disabled")
        if not items:
            empty = card(self.history_box, fg_color=theme.SURFACE)
            empty.pack(fill="x")
            ctk.CTkLabel(empty, text="Nothing here yet — finished downloads will show up here.",
                         font=F.body, text_color=theme.FAINT).pack(pady=22)
            return
        for item in items:
            row = ctk.CTkFrame(self.history_box, fg_color=theme.SURFACE, corner_radius=10, height=46,
                               border_width=1, border_color=theme.BORDER)
            row.pack(fill="x", pady=3)
            row.pack_propagate(False)
            ctk.CTkLabel(row, text=theme.ICONS["ok"], font=F.icon, text_color=theme.SUCCESS).pack(side="left", padx=(14, 10))
            title = ctk.CTkLabel(row, text=item.get("title", ""), font=F.body, text_color=theme.TEXT, anchor="w")
            title.pack(side="left", fill="x", expand=True)
            meta = ctk.CTkLabel(row, text=f'{item.get("res", "").split(" (")[0]}   {item.get("when", "")}',
                                font=F.small, text_color=theme.FAINT)
            meta.pack(side="right", padx=14)
            bind_hover(row, theme.SURFACE, theme.SURFACE_2)
            for w in (row, title, meta):
                w.bind("<Button-1>", lambda _e, it=item: self._reuse(it))

    def _reuse(self, item: dict) -> None:
        if item.get("url"):
            self.url_var.set(item["url"])
            self.entry.focus_set()
            self.app.toast("Link copied back into the box — press Enter to inspect", "info")
