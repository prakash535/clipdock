"""Main window: navigation, screen transitions, event pump, and glue to core/."""
from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk

from core.config import AUDIO_ONLY
from core.ffmpeg import FFMPEG_MISSING_MSG, find_ffmpeg
from core.ai import AIError, fetch_transcript, summarize
from core.jobs import COMPLETED, FAILED, PENDING, DownloadManager, friendly_error
from core.metadata import InspectError, InspectResult, inspect_url
from core.naming import clean_video_title
from core.store import Store
from ui import theme
from ui.anim import tween
from ui.screens.complete import CompleteScreen
from ui.screens.dashboard import DashboardScreen
from ui.screens.picker import PickerScreen
from ui.screens.queue import QueueScreen
from ui.screens.settings import SettingsScreen
from ui.theme import F
from ui.thumbs import ThumbLoader, make_logo
from ui.widgets import Toast, confirm, ghost_btn


class App(ctk.CTk):
    def __init__(self, store: Store | None = None, ffmpeg_dir: str | None = None, inspector=inspect_url) -> None:
        theme.apply_global()
        super().__init__(fg_color=theme.BG)
        theme.init_fonts()
        self.title("ClipDock")
        self.geometry("1060x740")
        self.minsize(880, 620)

        self.store = store or Store()
        self.ffmpeg_dir = ffmpeg_dir if ffmpeg_dir is not None else find_ffmpeg()
        self._inspector = inspector
        self.events: "queue.Queue[tuple]" = queue.Queue()
        self.manager = DownloadManager(
            self.ffmpeg_dir, self.events,
            max_workers=self.store.settings.get("max_workers", 3),
            download_subtitles=self.store.settings.get("download_subtitles", False),
        )
        self.thumbs = ThumbLoader()
        self._inspect_token = 0
        self._logged: set[int] = set()
        self._current = ""
        self._pending_jobs: set[int] = set()

        self._build_chrome()
        self.screens: dict[str, ctk.CTkFrame] = {
            "home": DashboardScreen(self.stage, self),
            "picker": PickerScreen(self.stage, self),
            "queue": QueueScreen(self.stage, self),
            "complete": CompleteScreen(self.stage, self),
            "settings": SettingsScreen(self.stage, self),
        }
        self._bind_keys()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show("home", animate=False)
        self.after(60, self._pump)
        # CTk resets the icon shortly after startup, so set ours afterwards
        self._icon = tk.PhotoImage(master=self, data=self._logo_png())
        self.after(300, lambda: self.iconphoto(False, self._icon))

    @staticmethod
    def _logo_png() -> bytes:
        import base64
        import io
        buf = io.BytesIO()
        make_logo(64).save(buf, "PNG")
        return base64.b64encode(buf.getvalue())

    # -- chrome (top bar, banner, stage) ------------------------------
    def _build_chrome(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        bar = ctk.CTkFrame(self, fg_color=theme.SURFACE, corner_radius=0, height=56)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)
        self._mini = ctk.CTkImage(make_logo(56), size=(28, 28))
        ctk.CTkLabel(bar, text="", image=self._mini).pack(side="left", padx=(20, 10))
        ctk.CTkLabel(bar, text="ClipDock", font=F.h2, text_color=theme.TEXT).pack(side="left")

        nav = ctk.CTkFrame(bar, fg_color="transparent")
        nav.pack(side="left", padx=36)
        self.nav_btns: dict[str, ctk.CTkButton] = {}
        for key, label in (("home", "Home"), ("queue", "Queue"), ("settings", "⚙ AI")):
            b = ctk.CTkButton(nav, text=label, width=84, height=34, corner_radius=9, font=F.body,
                              fg_color="transparent", hover_color=theme.SURFACE_3, text_color=theme.MUTED,
                              command=lambda k=key: self.show(k))
            b.pack(side="left", padx=2)
            self.nav_btns[key] = b

        self.banner = ctk.CTkFrame(self, fg_color=theme.mix(theme.WARN, theme.BG, 0.14), corner_radius=0)
        ctk.CTkLabel(self.banner, text=f"{theme.ICONS['warning']}  {FFMPEG_MISSING_MSG}", font=F.small,
                     text_color=theme.WARN, wraplength=980, justify="left").pack(padx=20, pady=8, anchor="w")
        if self.ffmpeg_dir is None:
            self.banner.grid(row=1, column=0, sticky="ew")

        self.stage = ctk.CTkFrame(self, fg_color=theme.BG, corner_radius=0)
        self.stage.grid(row=2, column=0, sticky="nsew")
        self.toast_w = Toast(self)

    def _bind_keys(self) -> None:
        self.bind("<Control-v>", self._ctrl_v)
        self.bind("<Control-1>", lambda _e: self.show("home"))
        self.bind("<Control-2>", lambda _e: self.show("queue"))
        self.bind("<Control-o>", lambda _e: self.open_folder())
        self.bind("<Control-a>", self._ctrl_a)
        self.bind("<Control-Return>", lambda _e: self.screens["picker"].download_now() if self._current == "picker" else None)
        self.bind("<Escape>", lambda _e: self.show("home") if self._current in ("picker", "complete") else None)

    def _ctrl_v(self, _e) -> str | None:
        if self._current == "home" and not isinstance(self.focus_get(), tk.Entry):
            self.screens["home"].paste()
            return "break"
        return None

    def _ctrl_a(self, _e) -> str | None:
        if self._current == "picker" and not isinstance(self.focus_get(), tk.Entry):
            self.screens["picker"].select_all_shortcut()
            return "break"
        return None

    # -- navigation ----------------------------------------------------
    def show(self, name: str, animate: bool = True) -> None:
        if name == self._current:
            if hasattr(self.screens[name], "on_show"):
                self.screens[name].on_show()
            return
        old = self.screens.get(self._current)
        if old is not None:
            old.place_forget()
        self._current = name
        screen = self.screens[name]
        if hasattr(screen, "on_show"):
            screen.on_show()
        screen.place(x=0, y=14 if animate else 0, relwidth=1, relheight=1)
        screen.lift()
        if animate:
            tween(self, 170, lambda t: screen.place_configure(y=round(14 * (1 - t))))
        for key, b in self.nav_btns.items():
            active = key == name or (key == "queue" and name == "complete") or (key == "home" and name == "picker")
            b.configure(fg_color=theme.SURFACE_3 if active else "transparent",
                        text_color=theme.TEXT if active else theme.MUTED)
        self._update_nav_badge()

    def _update_nav_badge(self) -> None:
        active = sum(1 for j in self.manager.jobs if j.status in (PENDING, "Downloading"))
        self.nav_btns["queue"].configure(text=f"Queue · {active}" if active else "Queue", width=104 if active else 84)

    def toast(self, text: str, kind: str = "info") -> None:
        self.toast_w.show(text, kind)

    # -- settings / folders -------------------------------------------
    @property
    def out_dir(self) -> str:
        return self.store.settings["out_dir"]

    def choose_folder(self) -> None:
        path = filedialog.askdirectory(initialdir=self.out_dir, parent=self, title="Choose download folder")
        if path:
            self.store.settings["out_dir"] = os.path.normpath(path)
            self.store.save_settings()
            if self._current == "home":
                self.screens["home"].on_show()

    def open_folder(self) -> None:
        os.makedirs(self.out_dir, exist_ok=True)
        try:
            os.startfile(self.out_dir)  # type: ignore[attr-defined]  # Windows only
        except (AttributeError, OSError):
            self.toast("Couldn't open the folder", "error")

    def clear_history(self) -> None:
        if confirm(self, "Clear history?", "This removes the list of recent downloads. Your files are not touched.",
                   "Clear", danger=True):
            self.store.clear_history()
            self.screens["home"].refresh_history()

    # -- inspect -------------------------------------------------------
    def inspect(self, url: str) -> None:
        self._inspect_token += 1
        token = self._inspect_token

        def work() -> None:
            try:
                res = self._inspector(url)
                self.events.put(("inspect_ok", token, res))
            except InspectError as exc:
                self.events.put(("inspect_err", token, str(exc)))
            except Exception as exc:  # noqa: BLE001
                self.events.put(("inspect_err", token, str(exc)))

        threading.Thread(target=work, daemon=True).start()

    # -- queue actions -------------------------------------------------
    def add_to_queue(self, result: InspectResult, chosen: list[tuple[int, dict]], res: str, start: bool) -> None:
        if res == AUDIO_ONLY and self.ffmpeg_dir is None:
            self.toast("MP3 needs FFmpeg, which isn't installed", "error")
            return
        self.store.settings["resolution"] = res
        self.store.save_settings()
        playlist = result.is_playlist
        width = max(2, len(str(len(result.entries))))
        for orig_idx, e in chosen:
            name = clean_video_title(e["title"], orig_idx + 1, numbered=playlist, width=width)
            self.manager.add(name, e["url"], res, result.title if playlist else None, e.get("thumbnail"), e.get("duration"))
        self.toast(f"Added {len(chosen)} to the queue", "success")
        self.show("queue")
        self.screens["queue"].rebuild()
        if start:
            self.start_queue()

    def start_queue(self) -> None:
        if self.manager.start(self.out_dir):
            self.screens["queue"].refresh_summary()
            self._update_nav_badge()

    def stop_queue(self) -> None:
        self.manager.stop()
        self.toast("Stopping the current download…", "warn")

    def remove_job(self, job_id: int) -> None:
        if self.manager.remove(job_id):
            self.screens["queue"].rebuild()
            self._update_nav_badge()

    def clear_finished(self) -> None:
        self.manager.clear_finished()
        self.screens["queue"].rebuild()

    def retry_failed(self) -> None:
        if self.manager.retry_failed():
            self.show("queue")
            self.screens["queue"].rebuild()
            self.start_queue()

    # -- event pump ----------------------------------------------------
    def _pump(self) -> None:
        self.thumbs.pump()
        jobs: set[int] = set()
        finished = False
        for _ in range(200):
            try:
                ev = self.events.get_nowait()
            except queue.Empty:
                break
            kind = ev[0]
            if kind == "job":
                jobs.add(ev[1])
            elif kind == "finished":
                finished = True
            elif kind == "inspect_ok":
                self._on_inspect_ok(ev[1], ev[2])
            elif kind == "inspect_err":
                self._on_inspect_err(ev[1], ev[2])
        for jid in jobs:
            self._on_job(jid)
        if finished:
            self._on_finished()
        self.after(60, self._pump)

    def _on_job(self, job_id: int) -> None:
        job = self.manager.get(job_id)
        if job is None:
            return
        if job.status == COMPLETED and job.id not in self._logged:
            self._logged.add(job.id)
            self.store.add_history(job.name, job.url, job.res, job.dest)
        self.screens["queue"].update_job(job_id)
        self._update_nav_badge()

    def _on_finished(self) -> None:
        self.screens["queue"].refresh_summary()
        self._update_nav_badge()
        counts = self.manager.counts()
        if counts[PENDING] == 0 and (counts[COMPLETED] or counts[FAILED]):
            self.show("complete")

    def _on_inspect_ok(self, token: int, res: InspectResult) -> None:
        if token != self._inspect_token:
            return
        home: DashboardScreen = self.screens["home"]  # type: ignore[assignment]
        home.set_loading(False)
        if not res.entries:
            home.set_error("No videos were found at that link.")
            return
        home.url_var.set("")
        self.screens["picker"].load(res)
        self.show("picker")

    def _on_inspect_err(self, token: int, message: str) -> None:
        if token != self._inspect_token:
            return
        self.screens["home"].set_error(friendly_error(Exception(message)))

    # -- AI summary ----------------------------------------------------
    def ai_summarize(self, job) -> None:
        """Open AI summary dialog and fetch transcript + summary in background."""
        from ui.widgets import AISummaryDialog
        dlg = AISummaryDialog(self, job.name, self)
        dlg.set_text("Fetching transcript…")

        provider = self.store.settings.get("ai_provider", "claude")
        api_key = self.store.settings.get("ai_api_key", "")

        def work() -> None:
            try:
                transcript = fetch_transcript(job.url)
                self.after(0, lambda: dlg.set_text("Generating summary…", f"Transcript: {len(transcript.split())} words"))
                result = summarize(transcript, provider, api_key)
                self.after(0, lambda: dlg.set_text(result, f"Powered by {provider.title()}"))
            except AIError as exc:
                self.after(0, lambda: dlg.set_text(f"⚠  {exc}"))
            except Exception as exc:
                self.after(0, lambda: dlg.set_text(f"⚠  Unexpected error: {exc}"))

        import threading
        threading.Thread(target=work, daemon=True).start()

    # -- shutdown ------------------------------------------------------
    def _on_close(self) -> None:
        if self.manager.running and not confirm(
                self, "Quit while downloading?", "A download is still running. Quitting will stop it.",
                "Quit", danger=True):
            return
        self.manager.stop()
        self.destroy()
