"""Persistent settings and download history (JSON in %APPDATA%\\YTDownloader)."""
from __future__ import annotations

import json
import os
import time

from core.config import DEFAULT_OUT_DIR, RESOLUTION_OPTIONS
from core.jobs import DEFAULT_WORKERS

HISTORY_LIMIT = 200


def default_store_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "YTDownloader")


class Store:
    def __init__(self, directory: str | None = None) -> None:
        self.dir = directory or default_store_dir()
        self.settings_path = os.path.join(self.dir, "settings.json")
        self.history_path = os.path.join(self.dir, "history.json")
        self.settings: dict = {
            "out_dir": DEFAULT_OUT_DIR,
            "resolution": RESOLUTION_OPTIONS[0],
            "max_workers": DEFAULT_WORKERS,
            "download_subtitles": False,
            "ai_provider": "claude",
            "ai_api_key": "",
        }
        self.history: list[dict] = []
        self.load()

    @staticmethod
    def _read(path: str, default):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return default

    def _write(self, path: str, data) -> None:
        try:
            os.makedirs(self.dir, exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, path)
        except OSError:
            pass  # persistence is best-effort; never crash the app over it

    def load(self) -> None:
        saved = self._read(self.settings_path, {})
        if isinstance(saved, dict):
            self.settings.update({k: v for k, v in saved.items() if k in self.settings})
        if self.settings["resolution"] not in RESOLUTION_OPTIONS:
            self.settings["resolution"] = RESOLUTION_OPTIONS[0]
        if not isinstance(self.settings.get("max_workers"), int):
            self.settings["max_workers"] = DEFAULT_WORKERS
        self.settings["max_workers"] = max(1, min(5, self.settings["max_workers"]))
        hist = self._read(self.history_path, [])
        self.history = hist if isinstance(hist, list) else []

    def save_settings(self) -> None:
        self._write(self.settings_path, self.settings)

    def add_history(self, title: str, url: str, res: str, path: str = "") -> None:
        self.history.insert(0, {"title": title, "url": url, "res": res, "path": path,
                                "when": time.strftime("%Y-%m-%d %H:%M")})
        del self.history[HISTORY_LIMIT:]
        self._write(self.history_path, self.history)

    def clear_history(self) -> None:
        self.history = []
        self._write(self.history_path, self.history)
