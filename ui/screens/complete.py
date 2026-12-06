"""Completion summary after the queue finishes."""
from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from core.formatting import plural
from core.jobs import COMPLETED, FAILED
from ui import theme
from ui.theme import F
from ui.widgets import card, ghost_btn, primary_btn

if TYPE_CHECKING:
    from ui.app import App


class CompleteScreen(ctk.CTkFrame):
    def __init__(self, master, app: "App") -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build()

    def _build(self) -> None:
        self.hero = ctk.CTkFrame(self, fg_color="transparent")
        self.hero.grid(row=0, column=0, pady=(34, 6))
        self.badge_bg = ctk.CTkFrame(self.hero, width=84, height=84, corner_radius=42,
                                     fg_color=theme.mix(theme.SUCCESS, theme.BG, 0.14))
        self.badge_bg.pack()
        self.badge_bg.pack_propagate(False)
        self.badge = ctk.CTkLabel(self.badge_bg, text=theme.ICONS["check"], font=F.icon_xl, text_color=theme.SUCCESS)
        self.badge.pack(expand=True)
        self.headline = ctk.CTkLabel(self.hero, text="", font=F.hero, text_color=theme.TEXT)
        self.headline.pack(pady=(14, 2))
        self.sub = ctk.CTkLabel(self.hero, text="", font=F.body, text_color=theme.MUTED)
        self.sub.pack()

        self.stats = ctk.CTkFrame(self, fg_color="transparent")
        self.stats.grid(row=1, column=0, pady=(16, 8))

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=theme.SURFACE_3,
                                             scrollbar_button_hover_color=theme.BORDER)
        self.scroll.grid(row=2, column=0, sticky="nsew", padx=90)

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=3, column=0, pady=(10, 22))
        primary_btn(row, "Open output folder", self.app.open_folder, width=170).pack(side="left", padx=5)
        self.retry = ghost_btn(row, "Retry failed", self.app.retry_failed, width=120, height=40)
        self.view_btn = ghost_btn(row, "View queue", lambda: self.app.show("queue"), width=110, height=40)
        self.view_btn.pack(side="left", padx=5)
        ghost_btn(row, "Download another", lambda: self.app.show("home"), width=150, height=40).pack(side="left", padx=5)

    def _stat(self, number: int, label: str, color: str) -> None:
        c = card(self.stats, fg_color=theme.SURFACE)
        c.pack(side="left", padx=6)
        ctk.CTkLabel(c, text=str(number), font=F.hero, text_color=color).pack(padx=34, pady=(10, 0))
        ctk.CTkLabel(c, text=label, font=F.small, text_color=theme.MUTED).pack(pady=(0, 10))

    def on_show(self) -> None:
        jobs = self.app.manager.jobs
        done = [j for j in jobs if j.status == COMPLETED]
        failed = [j for j in jobs if j.status == FAILED]
        ok = not failed
        self.badge.configure(text=theme.ICONS["check"] if ok else theme.ICONS["warning"],
                             text_color=theme.SUCCESS if ok else theme.WARN)
        self.badge_bg.configure(fg_color=theme.mix(theme.SUCCESS if ok else theme.WARN, theme.BG, 0.14))
        self.headline.configure(text="All done!" if ok else "Finished with some errors")
        self.sub.configure(text=f"{plural(len(done), 'download')} saved to {self.app.out_dir}")

        for w in self.stats.winfo_children():
            w.destroy()
        self._stat(len(done), "Downloaded", theme.SUCCESS)
        self._stat(len(failed), "Failed", theme.DANGER if failed else theme.FAINT)
        self._stat(len(jobs), "Total", theme.TEXT)

        for w in self.scroll.winfo_children():
            w.destroy()
        for title, items, color, glyph in (("Failed", failed, theme.DANGER, "warning"), ("Downloaded", done, theme.SUCCESS, "ok")):
            if not items:
                continue
            ctk.CTkLabel(self.scroll, text=f"{title} ({len(items)})", font=F.h2, text_color=color, anchor="w").pack(fill="x", pady=(10, 4))
            for j in items:
                r = ctk.CTkFrame(self.scroll, fg_color=theme.SURFACE, corner_radius=10, border_width=1, border_color=theme.BORDER)
                r.pack(fill="x", pady=3, padx=(0, 6))
                ctk.CTkLabel(r, text=theme.ICONS[glyph], font=F.icon, text_color=color).pack(side="left", padx=(14, 10), pady=12)
                col = ctk.CTkFrame(r, fg_color="transparent")
                col.pack(side="left", fill="x", expand=True, pady=8)
                ctk.CTkLabel(col, text=j.name, font=F.body, text_color=theme.TEXT, anchor="w").pack(fill="x")
                if j.status == FAILED:
                    ctk.CTkLabel(col, text=j.error, font=F.small, text_color=theme.DANGER, anchor="w").pack(fill="x")
                ctk.CTkLabel(r, text=j.quality, font=F.small, text_color=theme.FAINT).pack(side="right", padx=14)

        if failed:
            self.retry.pack(side="left", padx=5, before=self.view_btn)
        else:
            self.retry.pack_forget()
