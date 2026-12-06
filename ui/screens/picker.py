"""Inspection + selection screen: metadata header, quality, searchable lazy video list."""
from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

import customtkinter as ctk

from core.config import RESOLUTION_OPTIONS
from core.formatting import fmt_duration, plural
from core.metadata import InspectResult
from ui import theme
from ui.theme import F
from ui.widgets import bind_hover, card, chip, ghost_btn, icon_btn, primary_btn

if TYPE_CHECKING:
    from ui.app import App

BATCH = 25  # rows rendered per step; keeps 500+ video playlists responsive
THUMB = (96, 54)


class VideoList(ctk.CTkScrollableFrame):
    """Lazily rendered checklist: only the rows near the viewport exist as widgets."""

    def __init__(self, master, app: "App", on_change) -> None:
        super().__init__(master, fg_color="transparent", scrollbar_button_color=theme.SURFACE_3,
                         scrollbar_button_hover_color=theme.BORDER)
        self.app = app
        self.on_change = on_change
        self.entries: list[dict] = []
        self.selected: set[int] = set()
        self.shown: list[int] = []  # indices passing the current filter
        self.rendered = 0
        self.vars: dict[int, tk.BooleanVar] = {}
        self._poll_job = None

    def set_entries(self, entries: list[dict]) -> None:
        self.entries = entries
        self.selected = set(range(len(entries)))
        self.apply_filter("")
        if self._poll_job is None:
            self._poll()

    def apply_filter(self, text: str) -> None:
        q = text.strip().lower()
        self.shown = [i for i, e in enumerate(self.entries) if q in (e["title"] or "").lower()]
        for w in self.winfo_children():
            w.destroy()
        self.vars.clear()
        self.rendered = 0
        self._parent_canvas.yview_moveto(0)
        self.render_more()
        if not self.shown:
            ctk.CTkLabel(self, text="No videos match your search", font=F.body, text_color=theme.FAINT).pack(pady=40)

    def render_more(self) -> None:
        end = min(self.rendered + BATCH, len(self.shown))
        for pos in range(self.rendered, end):
            self._row(self.shown[pos])
        self.rendered = end

    def _poll(self) -> None:
        """Load more rows when the user scrolls near the bottom (or the viewport isn't full yet)."""
        try:
            if self.rendered < len(self.shown):
                top, bottom = self._parent_canvas.yview()
                if bottom > 0.82 or (top, bottom) == (0.0, 1.0):
                    self.render_more()
            self._poll_job = self.after(140, self._poll)
        except tk.TclError:
            self._poll_job = None

    def _row(self, idx: int) -> None:
        e = self.entries[idx]
        row = ctk.CTkFrame(self, fg_color=theme.SURFACE, corner_radius=10, height=66,
                           border_width=1, border_color=theme.BORDER)
        row.pack(fill="x", pady=3, padx=(0, 6))
        row.pack_propagate(False)
        var = tk.BooleanVar(value=idx in self.selected)
        self.vars[idx] = var
        cb = ctk.CTkCheckBox(row, text="", variable=var, width=24, checkbox_width=20, checkbox_height=20,
                             corner_radius=6, border_width=2, fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER,
                             border_color=theme.FAINT, checkmark_color="#FFFFFF",
                             command=lambda i=idx: self._toggled(i))
        cb.pack(side="left", padx=(14, 8))
        num = ctk.CTkLabel(row, text=f"{idx + 1}", width=28, font=F.mono, text_color=theme.FAINT)
        num.pack(side="left")
        thumb = ctk.CTkLabel(row, text="", image=self.app.thumbs.placeholder(THUMB, 8), width=THUMB[0], height=THUMB[1])
        thumb.pack(side="left", padx=(4, 12))
        self.app.thumbs.request(e.get("thumbnail"), THUMB, 8, lambda img, t=thumb: t.configure(image=img))
        dur = ctk.CTkLabel(row, text=fmt_duration(e.get("duration")), font=F.mono, text_color=theme.MUTED, width=56)
        dur.pack(side="right", padx=(8, 16))
        title = ctk.CTkLabel(row, text=e["title"], font=F.body, text_color=theme.TEXT, anchor="w", justify="left")
        title.pack(side="left", fill="x", expand=True)
        bind_hover(row, theme.SURFACE, theme.SURFACE_2)
        for w in (row, num, thumb, title, dur):
            w.bind("<Button-1>", lambda _e, i=idx, v=var: self._click(i, v))

    def _click(self, idx: int, var: tk.BooleanVar) -> None:
        var.set(not var.get())
        self._toggled(idx)

    def _toggled(self, idx: int) -> None:
        var = self.vars.get(idx)
        if var is None:
            return
        (self.selected.add if var.get() else self.selected.discard)(idx)
        self.on_change()

    def select_shown(self, on: bool) -> None:
        for i in self.shown:
            (self.selected.add if on else self.selected.discard)(i)
        for i, var in self.vars.items():
            var.set(i in self.selected)
        self.on_change()


class PickerScreen(ctk.CTkFrame):
    def __init__(self, master, app: "App") -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.result: InspectResult | None = None
        self.res_var = tk.StringVar(value=RESOLUTION_OPTIONS[0])
        self.count_var = tk.StringVar()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build()

    def _build(self) -> None:
        pad = dict(padx=28)
        # header card (rebuilt per load)
        self.header = card(self)
        self.header.grid(row=0, column=0, sticky="ew", pady=(18, 10), **pad)

        # toolbar (playlists only)
        self.toolbar = ctk.CTkFrame(self, fg_color="transparent")
        self.toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 6), **pad)
        self.search = ctk.CTkEntry(
            self.toolbar, height=38, corner_radius=10, border_width=1,
            border_color=theme.BORDER, fg_color=theme.SURFACE_2, text_color=theme.TEXT, font=F.body,
            placeholder_text="Search videos…", placeholder_text_color=theme.FAINT, width=280)
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda _e: self._search_later())
        self._search_job = None
        ghost_btn(self.toolbar, "Select all", lambda: self.list.select_shown(True), width=96, height=38).pack(side="left", padx=(10, 6))
        ghost_btn(self.toolbar, "Deselect all", lambda: self.list.select_shown(False), width=104, height=38).pack(side="left")
        ctk.CTkLabel(self.toolbar, textvariable=self.count_var, font=F.body_b, text_color=theme.ACCENT_HOVER).pack(side="right", padx=6)

        self.list = VideoList(self, self.app, self._update_count)
        self.list.grid(row=2, column=0, sticky="nsew", **pad)

        self.single_note = ctk.CTkFrame(self, fg_color="transparent")  # stand-in for the list on single videos

        # footer
        foot = ctk.CTkFrame(self, fg_color=theme.SURFACE, corner_radius=0, border_width=0)
        foot.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x", padx=28, pady=14)
        ghost_btn(row, "Cancel", lambda: self.app.show("home"), width=90, height=40).pack(side="left")
        self.go_btn = primary_btn(row, "Download", self.download_now, width=150)
        self.go_btn.pack(side="right")
        self.add_btn = ghost_btn(row, "Add to queue", self.add_only, width=130, height=40)
        self.add_btn.pack(side="right", padx=(0, 10))

    # -- loading -------------------------------------------------------
    def load(self, result: InspectResult) -> None:
        self.result = result
        self.res_var.set(self.app.store.settings.get("resolution", RESOLUTION_OPTIONS[0]))
        self._clear_search()
        self._build_header(result)
        if result.is_playlist:
            self.toolbar.grid()
            self.single_note.grid_remove()
            self.list.grid()
            self.list.set_entries(result.entries)
        else:
            self.toolbar.grid_remove()
            self.list.grid_remove()
            self.list.set_entries([])
            self.single_note.grid(row=2, column=0, sticky="nsew")
        self._update_count()

    def _build_header(self, r: InspectResult) -> None:
        for w in self.header.winfo_children():
            w.destroy()
        big = (192, 108)
        thumb = ctk.CTkLabel(self.header, text="", image=self.app.thumbs.placeholder(big, 12), width=big[0], height=big[1])
        thumb.pack(side="left", padx=16, pady=16)
        self.app.thumbs.request(r.thumbnail, big, 12, lambda img: thumb.configure(image=img))

        body = ctk.CTkFrame(self.header, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, pady=14)
        kind = "PLAYLIST" if r.is_playlist else "VIDEO"
        ctk.CTkLabel(body, text=kind, font=F.small_b, text_color=theme.ACCENT_HOVER, anchor="w").pack(fill="x")
        ctk.CTkLabel(body, text=r.title, font=F.title, text_color=theme.TEXT, anchor="w", justify="left",
                     wraplength=520).pack(fill="x", pady=(2, 4))
        bits = [b for b in (r.channel,
                            plural(len(r.entries), "video") if r.is_playlist else fmt_duration(r.duration)) if b]
        ctk.CTkLabel(body, text="  ·  ".join(bits), font=F.body, text_color=theme.MUTED, anchor="w").pack(fill="x")

        chips = ctk.CTkFrame(body, fg_color="transparent")
        chips.pack(fill="x", pady=(10, 0))
        if r.resolutions:
            ctk.CTkLabel(chips, text="Available", font=F.small, text_color=theme.FAINT).pack(side="left", padx=(0, 8))
            for label in r.resolutions[:7]:
                chip(chips, label, theme.TEXT).pack(side="left", padx=(0, 6))
        else:
            ctk.CTkLabel(chips, text="Resolutions are detected per video when the download starts.",
                         font=F.small, text_color=theme.FAINT).pack(side="left")

        side = ctk.CTkFrame(self.header, fg_color="transparent")
        side.pack(side="right", padx=18, pady=16, anchor="n")
        ctk.CTkLabel(side, text="Quality", font=F.small, text_color=theme.FAINT, anchor="w").pack(fill="x")
        ctk.CTkOptionMenu(
            side, variable=self.res_var, values=RESOLUTION_OPTIONS, width=170, height=36, corner_radius=9,
            fg_color=theme.SURFACE_2, button_color=theme.SURFACE_3, button_hover_color=theme.BORDER,
            dropdown_fg_color=theme.SURFACE_2, dropdown_hover_color=theme.SURFACE_3, dropdown_text_color=theme.TEXT,
            text_color=theme.TEXT, font=F.body, dropdown_font=F.body,
        ).pack(pady=(4, 0))

    # -- selection / actions ------------------------------------------
    def _clear_search(self) -> None:
        if self.search.get():
            self.search.delete(0, "end")
        if not self.search.get() and hasattr(self.search, "_activate_placeholder"):
            self.search._activate_placeholder()  # CustomTkinter hides it after delete() while "focused"

    def _search_later(self) -> None:
        if self._search_job:
            self.after_cancel(self._search_job)
        self._search_job = self.after(180, lambda: self.list.apply_filter(self.search.get()))

    def _update_count(self) -> None:
        r = self.result
        if r is None:
            return
        n = len(self.list.selected) if r.is_playlist else 1
        total = len(r.entries)
        self.count_var.set(f"{n} of {total} selected")
        state = "normal" if n else "disabled"
        self.go_btn.configure(text=f"Download {n}" if r.is_playlist else "Download", state=state)
        self.add_btn.configure(state=state)

    def select_all_shortcut(self) -> None:
        if self.result and self.result.is_playlist:
            self.list.select_shown(True)

    def _chosen(self) -> list[tuple[int, dict]]:
        r = self.result
        if r is None:
            return []
        if not r.is_playlist:
            return [(0, r.entries[0])]
        return [(i, r.entries[i]) for i in sorted(self.list.selected)]

    def add_only(self) -> None:
        self._submit(start=False)

    def download_now(self) -> None:
        self._submit(start=True)

    def _submit(self, start: bool) -> None:
        chosen = self._chosen()
        if chosen and self.result:
            self.app.add_to_queue(self.result, chosen, self.res_var.get(), start)
