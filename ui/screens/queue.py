"""Download queue: one card per job with thumbnail, progress, speed, ETA and status."""
from __future__ import annotations

import threading
from typing import TYPE_CHECKING

import customtkinter as ctk

from core.ai import AIError, fetch_transcript, summarize
from core.formatting import fmt_duration, fmt_eta, fmt_speed
from core.jobs import COMPLETED, DOWNLOADING, FAILED, PENDING, Job
from ui import theme
from ui.theme import F
from ui.widgets import AISummaryDialog, Pill, card, chip, ghost_btn, icon_btn, primary_btn

if TYPE_CHECKING:
    from ui.app import App

THUMB = (112, 63)


class JobCard(ctk.CTkFrame):
    def __init__(self, master, app: "App", job: Job) -> None:
        super().__init__(master, fg_color=theme.SURFACE, corner_radius=12, border_width=1, border_color=theme.BORDER)
        self.app, self.job = app, job
        self.shown = 0.0  # animated bar value
        self.target = 0.0

        self.thumb = ctk.CTkLabel(self, text="", image=app.thumbs.placeholder(THUMB, 9), width=THUMB[0], height=THUMB[1])
        self.thumb.pack(side="left", padx=14, pady=14)
        app.thumbs.request(job.thumbnail, THUMB, 9, lambda img: self.thumb.configure(image=img))

        right = ctk.CTkFrame(self, fg_color="transparent", width=150, height=32)
        right.pack(side="right", padx=(8, 12), pady=12, anchor="n")
        right.pack_propagate(False)
        self.remove_btn = icon_btn(right, "close", lambda: app.remove_job(job.id), size=30, hover=theme.SURFACE_3)
        self.remove_btn.pack(side="right")
        self.ai_btn = ghost_btn(right, "✦ Summarize", lambda: app.ai_summarize(job),
                                width=100, height=28, font=F.small,
                                text_color=theme.ACCENT, border_color=theme.mix(theme.ACCENT, theme.SURFACE, 0.4))
        self.pill = Pill(right, "Pending", theme.WARN)
        self.pill.pack(side="right", padx=(0, 6))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, pady=12)
        self.title = ctk.CTkLabel(body, text=job.name, font=F.body_b, text_color=theme.TEXT, anchor="w", justify="left")
        self.title.pack(fill="x")
        meta = ctk.CTkFrame(body, fg_color="transparent")
        meta.pack(fill="x", pady=(5, 8))
        chip(meta, job.quality, theme.TEXT).pack(side="left", padx=(0, 6))
        chip(meta, job.fmt).pack(side="left", padx=(0, 6))
        if job.subfolder:
            chip(meta, f"{theme.ICONS['folder']}  {job.subfolder}"[:42]).pack(side="left", padx=(0, 6))
        if job.duration:
            ctk.CTkLabel(meta, text=fmt_duration(job.duration), font=F.mono, text_color=theme.FAINT).pack(side="left", padx=4)

        self.bar = ctk.CTkProgressBar(body, height=7, corner_radius=4, fg_color=theme.SURFACE_3, progress_color=theme.INFO)
        self.bar.set(0)
        self.bar.pack(fill="x")
        stats = ctk.CTkFrame(body, fg_color="transparent")
        stats.pack(fill="x", pady=(6, 0))
        self.pct = ctk.CTkLabel(stats, text="0%", font=F.mono, text_color=theme.MUTED, width=48, anchor="w")
        self.pct.pack(side="left")
        self.detail = ctk.CTkLabel(stats, text="", font=F.mono, text_color=theme.MUTED, anchor="w")
        self.detail.pack(side="left", fill="x", expand=True)
        self.refresh()

    def refresh(self) -> None:
        j = self.job
        color = theme.STATUS_COLOR.get(j.status, theme.MUTED)
        label = "Finalizing" if (j.status == DOWNLOADING and j.finalizing) else j.status
        self.pill.set(label, color)
        self.bar.configure(progress_color=color if j.percent > 0 else theme.SURFACE_3)
        self.target = j.percent / 100
        self.pct.configure(text=f"{j.percent:.0f}%" if j.status != PENDING else "")
        if j.status == DOWNLOADING:
            bits = [fmt_speed(j.speed), f"ETA {fmt_eta(j.eta)}" if j.eta is not None else ""]
            self.detail.configure(text="   ".join(b for b in bits if b) or ("Merging…" if j.finalizing else "Starting…"),
                                  text_color=theme.MUTED)
        elif j.status == FAILED:
            self.detail.configure(text=j.error, text_color=theme.DANGER)
        elif j.status == COMPLETED:
            self.detail.configure(text="Saved", text_color=theme.SUCCESS)
        else:
            self.detail.configure(text="Waiting in queue", text_color=theme.FAINT)
        self.remove_btn.configure(state="disabled" if j.status == DOWNLOADING else "normal")
        # Show summarize button only for completed jobs when an AI key is configured
        has_key = bool(self.app.store.settings.get("ai_api_key", ""))
        if j.status == COMPLETED and has_key:
            self.ai_btn.pack(side="right", padx=(0, 6))
        else:
            self.ai_btn.pack_forget()

    def tick(self) -> bool:
        """Ease the bar toward its target. Returns True while still animating."""
        diff = self.target - self.shown
        if abs(diff) < 0.002:
            if self.shown != self.target:
                self.shown = self.target
                self.bar.set(self.shown)
            return False
        self.shown += diff * 0.3
        self.bar.set(self.shown)
        return True


class QueueScreen(ctk.CTkFrame):
    def __init__(self, master, app: "App") -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.cards: dict[int, JobCard] = {}
        self._ticking = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build()

    def _build(self) -> None:
        pad = dict(padx=28)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(20, 10), **pad)
        top = ctk.CTkFrame(head, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="Download queue", font=F.title, text_color=theme.TEXT).pack(side="left")
        workers = self.app.manager.max_workers
        self.start_btn = primary_btn(top, f"Start  ({workers} parallel)", self.app.start_queue, width=170, height=38)
        self.start_btn.pack(side="right")
        self.stop_btn = ghost_btn(top, "Stop", self.app.stop_queue, width=80, height=38,
                                  text_color=theme.DANGER, border_color=theme.mix(theme.DANGER, theme.BG, 0.5))
        self.retry_btn = ghost_btn(top, "Retry failed", self.app.retry_failed, width=110, height=38)
        self.clear_btn = ghost_btn(top, "Clear finished", self.app.clear_finished, width=120, height=38)
        self.clear_btn.pack(side="right", padx=(0, 10))

        stats = ctk.CTkFrame(head, fg_color="transparent")
        stats.pack(fill="x", pady=(10, 0))
        self.stat_pills: dict[str, Pill] = {}
        for status in (PENDING, DOWNLOADING, COMPLETED, FAILED):
            p = Pill(stats, f"0 {status.lower()}", theme.STATUS_COLOR[status], bg=theme.BG)
            p.pack(side="left", padx=(0, 8))
            self.stat_pills[status] = p

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=theme.SURFACE_3,
                                             scrollbar_button_hover_color=theme.BORDER)
        self.scroll.grid(row=1, column=0, sticky="nsew", **pad)

        self.empty = ctk.CTkFrame(self, fg_color="transparent")
        ctk.CTkLabel(self.empty, text=theme.ICONS["download"], font=F.icon_xl, text_color=theme.FAINT).pack(pady=(80, 10))
        ctk.CTkLabel(self.empty, text="Your queue is empty", font=F.h2, text_color=theme.TEXT).pack()
        ctk.CTkLabel(self.empty, text="Inspect a link and add some videos to get started.",
                     font=F.body, text_color=theme.MUTED).pack(pady=(4, 14))
        primary_btn(self.empty, "Add videos", lambda: self.app.show("home"), width=130).pack()

        foot = ctk.CTkFrame(self, fg_color=theme.SURFACE, corner_radius=0)
        foot.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x", padx=28, pady=(8, 4))
        ctk.CTkLabel(row, text=theme.ICONS["folder"], font=F.icon, text_color=theme.MUTED).pack(side="left", padx=(0, 8))
        self.dest = ctk.CTkLabel(row, text="", font=F.body, text_color=theme.MUTED, anchor="w")
        self.dest.pack(side="left", fill="x", expand=True)
        ghost_btn(row, "Open folder", self.app.open_folder, width=110, height=32).pack(side="right")
        ghost_btn(row, "Add more", lambda: self.app.show("home"), width=90, height=32).pack(side="right", padx=(0, 8))

        opts_row = ctk.CTkFrame(foot, fg_color="transparent")
        opts_row.pack(fill="x", padx=28, pady=(0, 8))
        ctk.CTkLabel(opts_row, text="Parallel downloads:", font=F.small, text_color=theme.MUTED).pack(side="left")
        self._workers_var = ctk.IntVar(value=self.app.manager.max_workers)
        self._workers_lbl = ctk.CTkLabel(opts_row, text=str(self.app.manager.max_workers),
                                         font=F.mono, text_color=theme.TEXT, width=20)
        self._workers_lbl.pack(side="left", padx=(6, 2))
        ctk.CTkSlider(opts_row, from_=1, to=5, number_of_steps=4, variable=self._workers_var,
                      width=100, height=16, command=self._on_workers_change).pack(side="left", padx=(4, 20))
        self._subs_var = ctk.BooleanVar(value=self.app.store.settings.get("download_subtitles", False))
        ctk.CTkCheckBox(opts_row, text="Download subtitles (SRT)", variable=self._subs_var,
                        font=F.small, text_color=theme.MUTED, checkbox_width=16, checkbox_height=16,
                        command=self._on_subs_change).pack(side="left")

    # -- rendering -----------------------------------------------------
    def on_show(self) -> None:
        self.rebuild()
        self.dest.configure(text=self.app.out_dir)
        self._start_ticker()

    def rebuild(self) -> None:
        """Rebuild cards (when jobs were added/removed)."""
        jobs = self.app.manager.jobs
        for w in self.scroll.winfo_children():
            w.destroy()
        self.cards.clear()
        for job in jobs:
            c = JobCard(self.scroll, self.app, job)
            c.pack(fill="x", pady=4, padx=(0, 6))
            c.shown = c.target
            c.bar.set(c.shown)
            self.cards[job.id] = c
        if jobs:
            self.empty.grid_forget()
            self.scroll.grid(row=1, column=0, sticky="nsew", padx=28)
        else:
            self.scroll.grid_forget()
            self.empty.grid(row=1, column=0, sticky="nsew")
        self.refresh_summary()

    def update_job(self, job_id: int) -> None:
        c = self.cards.get(job_id)
        if c:
            c.refresh()
            self._start_ticker()
        self.refresh_summary()

    def refresh_summary(self) -> None:
        counts = self.app.manager.counts()
        for status, pill in self.stat_pills.items():
            pill.set(f"{counts[status]} {status.lower()}", theme.STATUS_COLOR[status] if counts[status] else theme.FAINT)
        running = self.app.manager.running
        workers = self.app.manager.max_workers
        active = self.app.manager.counts()[DOWNLOADING]
        dl_text = f"Downloading  {active}/{workers}…" if running else f"Start  ({workers} parallel)"
        self.start_btn.configure(state="disabled" if running or not counts[PENDING] else "normal",
                                 text=dl_text, width=170)
        if running:
            self.stop_btn.pack(side="right", padx=(0, 10), before=self.clear_btn)
        else:
            self.stop_btn.pack_forget()
        if counts[FAILED] and not running:
            self.retry_btn.pack(side="right", padx=(0, 10), before=self.clear_btn)
        else:
            self.retry_btn.pack_forget()
        self.clear_btn.configure(state="normal" if counts[COMPLETED] + counts[FAILED] else "disabled")

    def _on_workers_change(self, val) -> None:
        n = int(round(float(val)))
        self._workers_lbl.configure(text=str(n))
        self.app.manager.max_workers = n
        self.app.store.settings["max_workers"] = n
        self.app.store.save_settings()
        workers = n
        active = self.app.manager.counts()[DOWNLOADING]
        running = self.app.manager.running
        dl_text = f"Downloading  {active}/{workers}…" if running else f"Start  ({workers} parallel)"
        self.start_btn.configure(text=dl_text, width=170)

    def _on_subs_change(self) -> None:
        val = bool(self._subs_var.get())
        self.app.manager.download_subtitles = val
        self.app.store.settings["download_subtitles"] = val
        self.app.store.save_settings()

    def _start_ticker(self) -> None:
        if not self._ticking:
            self._ticking = True
            self._tick()

    def _tick(self) -> None:
        busy = False
        for c in self.cards.values():
            try:
                busy |= c.tick()
            except Exception:
                pass
        if busy or self.app.manager.running:
            self.after(33, self._tick)
        else:
            self._ticking = False
