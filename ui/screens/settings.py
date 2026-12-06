"""AI Settings screen — configure API keys for Claude and OpenAI."""
from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from ui import theme
from ui.theme import F
from ui.widgets import ghost_btn, primary_btn

if TYPE_CHECKING:
    from ui.app import App


class SettingsScreen(ctk.CTkFrame):
    def __init__(self, master, app: "App") -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._build()

    def _build(self) -> None:
        pad = dict(padx=28)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(20, 10), **pad)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(head, text="Settings", font=F.title, text_color=theme.TEXT).pack(side="left")

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", **pad)
        body.grid_columnconfigure(0, weight=1)

        # ---- AI section ----
        self._section(body, "✦  AI Summary", row=0,
                      desc="Summarize any downloaded video's transcript using an AI model. "
                           "Your API key is stored locally and never sent anywhere except the provider's API.")

        # Provider picker
        r1 = ctk.CTkFrame(body, fg_color="transparent")
        r1.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(r1, text="Provider", font=F.body, text_color=theme.MUTED, width=120, anchor="w").pack(side="left")
        self._provider_var = ctk.StringVar(value=self.app.store.settings.get("ai_provider", "claude"))
        ctk.CTkSegmentedButton(r1, values=["claude", "openai"], variable=self._provider_var,
                               font=F.body, width=200,
                               selected_color=theme.ACCENT, selected_hover_color=theme.ACCENT_HOVER,
                               unselected_color=theme.SURFACE_3, fg_color=theme.SURFACE_2).pack(side="left")

        # API key entry
        r2 = ctk.CTkFrame(body, fg_color="transparent")
        r2.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(r2, text="API Key", font=F.body, text_color=theme.MUTED, width=120, anchor="w").pack(side="left")
        self._key_var = ctk.StringVar(value=self.app.store.settings.get("ai_api_key", ""))
        self._key_entry = ctk.CTkEntry(r2, textvariable=self._key_var, placeholder_text="sk-… or sk-ant-…",
                                       width=320, show="•", font=F.mono)
        self._key_entry.pack(side="left")
        self._show_btn = ghost_btn(r2, "Show", self._toggle_show, width=60, height=34)
        self._show_btn.pack(side="left", padx=(8, 0))
        self._showing = False

        # Hint
        ctk.CTkLabel(body, text="Get a free Claude key at console.anthropic.com · OpenAI key at platform.openai.com",
                     font=F.small, text_color=theme.FAINT, anchor="w").grid(row=3, column=0, sticky="w", pady=(0, 20))

        # Save button
        primary_btn(body, "Save", self._save, width=100).grid(row=4, column=0, sticky="w")
        self._saved_lbl = ctk.CTkLabel(body, text="", font=F.small, text_color=theme.SUCCESS)
        self._saved_lbl.grid(row=5, column=0, sticky="w", pady=(6, 0))

    def _section(self, parent, title: str, row: int, desc: str = "") -> None:
        ctk.CTkLabel(parent, text=title, font=F.h2, text_color=theme.TEXT, anchor="w").grid(
            row=row, column=0, sticky="w", pady=(0, 4))
        if desc:
            ctk.CTkLabel(parent, text=desc, font=F.small, text_color=theme.MUTED, anchor="w",
                         wraplength=680, justify="left").grid(row=row, column=0, sticky="w",
                                                              pady=(24, 8))

    def _toggle_show(self) -> None:
        self._showing = not self._showing
        self._key_entry.configure(show="" if self._showing else "•")
        self._show_btn.configure(text="Hide" if self._showing else "Show")

    def _save(self) -> None:
        key = self._key_var.get().strip()
        provider = self._provider_var.get()
        self.app.store.settings["ai_api_key"] = key
        self.app.store.settings["ai_provider"] = provider
        self.app.store.save_settings()
        self.app.screens["queue"].rebuild()
        self._saved_lbl.configure(text="✓  Saved")
        self.after(2500, lambda: self._saved_lbl.configure(text=""))

    def on_show(self) -> None:
        self._key_var.set(self.app.store.settings.get("ai_api_key", ""))
        self._provider_var.set(self.app.store.settings.get("ai_provider", "claude"))
