"""Download queue: Job model and a parallel DownloadManager (no UI imports)."""
from __future__ import annotations

import itertools
import queue
import threading
from dataclasses import dataclass

from yt_dlp.utils import DownloadCancelled

from core.config import AUDIO_ONLY
from core.downloader import Progress, download_one

PENDING, DOWNLOADING, COMPLETED, FAILED = "Pending", "Downloading", "Completed", "Failed"

DEFAULT_WORKERS = 3


@dataclass
class Job:
    id: int
    name: str  # clean file name (already numbered if from a playlist)
    url: str
    res: str
    subfolder: str | None = None
    thumbnail: str | None = None
    duration: int | None = None
    status: str = PENDING
    percent: float = 0.0
    speed: float | None = None
    eta: int | None = None
    finalizing: bool = False
    error: str = ""
    dest: str = ""

    @property
    def fmt(self) -> str:
        return "MP3" if self.res == AUDIO_ONLY else "MP4"

    @property
    def quality(self) -> str:
        return "Audio" if self.res == AUDIO_ONLY else self.res.split(" (")[0].replace("Best Video", "Best")

    def as_dict(self) -> dict:
        return {"name": self.name, "url": self.url, "res": self.res, "subfolder": self.subfolder}


class DownloadManager:
    """Runs pending jobs concurrently on a pool of worker threads.

    Workers mutate Job objects directly and post ("job", job_id) / ("finished",)
    events on `events`; the UI thread drains that queue and re-reads job fields.
    """

    def __init__(self, ffmpeg_dir: str | None, events: "queue.Queue[tuple]",
                 downloader=download_one, max_workers: int = DEFAULT_WORKERS,
                 download_subtitles: bool = False) -> None:
        self.ffmpeg_dir = ffmpeg_dir
        self.events = events
        self._download = downloader
        self.max_workers = max_workers
        self.download_subtitles = download_subtitles
        self.jobs: list[Job] = []
        self._ids = itertools.count(1)
        self._threads: list[threading.Thread] = []
        self._cancel = threading.Event()
        self._lock = threading.Lock()       # protect job-claim step
        self._active_lock = threading.Lock()
        self._active_count = 0              # workers currently alive

    # -- queue editing -------------------------------------------------
    def add(self, name: str, url: str, res: str, subfolder: str | None = None,
            thumbnail: str | None = None, duration: int | None = None) -> Job:
        job = Job(next(self._ids), name, url, res, subfolder, thumbnail, duration)
        self.jobs.append(job)
        return job

    def remove(self, job_id: int) -> bool:
        job = self.get(job_id)
        if job is None or job.status == DOWNLOADING:
            return False
        self.jobs.remove(job)
        return True

    def clear_finished(self) -> None:
        self.jobs = [j for j in self.jobs if j.status not in (COMPLETED, FAILED)]

    def retry_failed(self) -> int:
        n = 0
        for j in self.jobs:
            if j.status == FAILED:
                j.status, j.percent, j.error, j.speed, j.eta, j.finalizing = PENDING, 0.0, "", None, None, False
                n += 1
        return n

    def get(self, job_id: int) -> Job | None:
        return next((j for j in self.jobs if j.id == job_id), None)

    def counts(self) -> dict[str, int]:
        c = {PENDING: 0, DOWNLOADING: 0, COMPLETED: 0, FAILED: 0}
        for j in self.jobs:
            c[j.status] = c.get(j.status, 0) + 1
        return c

    @property
    def running(self) -> bool:
        return any(t.is_alive() for t in self._threads)

    # -- run control ---------------------------------------------------
    def start(self, out_dir: str) -> bool:
        if self.running or not any(j.status == PENDING for j in self.jobs):
            return False
        self._cancel.clear()
        n = min(self.max_workers, sum(1 for j in self.jobs if j.status == PENDING))
        with self._active_lock:
            self._active_count = n
        self._threads = []
        for _ in range(n):
            t = threading.Thread(target=self._worker, args=(out_dir,), daemon=True)
            self._threads.append(t)
            t.start()
        return True

    def stop(self) -> None:
        """Abort all active downloads (they return to Pending) and stop the pool."""
        self._cancel.set()

    def _worker(self, out_dir: str) -> None:
        try:
            while not self._cancel.is_set():
                with self._lock:
                    job = next((j for j in self.jobs if j.status == PENDING), None)
                    if job is None:
                        break
                    job.status, job.percent, job.error, job.finalizing = DOWNLOADING, 0.0, "", False
                self.events.put(("job", job.id))

                def on_info(p: Progress, job: Job = job) -> None:
                    job.percent, job.speed, job.eta, job.finalizing = p.percent, p.speed, p.eta, p.finalizing
                    self.events.put(("job", job.id))

                try:
                    job.dest = self._download(job.as_dict(), out_dir, self.ffmpeg_dir,
                                              on_info=on_info, cancel=self._cancel,
                                              download_subtitles=self.download_subtitles) or ""
                    job.status, job.percent, job.speed, job.eta, job.finalizing = COMPLETED, 100.0, None, None, False
                except DownloadCancelled:
                    job.status, job.percent, job.speed, job.eta, job.finalizing = PENDING, 0.0, None, None, False
                except Exception as exc:  # noqa: BLE001
                    job.status, job.error = FAILED, friendly_error(exc)
                    job.speed = job.eta = None
                self.events.put(("job", job.id))
        finally:
            with self._active_lock:
                self._active_count -= 1
                if self._active_count == 0:
                    self.events.put(("finished",))


def friendly_error(exc: Exception) -> str:
    """Short, readable reason for a failed download."""
    text = str(exc)
    low = text.lower()
    for marker, msg in (
        ("ffmpeg", "FFmpeg is missing or failed"),
        ("private video", "This video is private"),
        ("video unavailable", "Video unavailable"),
        ("is unavailable", "Video unavailable (deleted, private or blocked)"),
        ("unsupported url", "That link isn't supported - use a YouTube video or playlist URL"),
        ("is not a valid url", "That doesn't look like a valid link"),
        ("members-only", "Members-only video"),
        ("confirm your age", "Age-restricted - sign-in required"),
        ("has been removed", "Video was removed"),
        ("sign in", "Sign-in required (age/members-only)"),
        ("not available in your country", "Not available in your country"),
        ("requested format is not available", "Selected quality is not available"),
        ("urlopen error", "Network error - check your connection"),
        ("timed out", "Network timed out"),
        ("unable to download", "Network error - check your connection"),
    ):
        if marker in low:
            return msg
    text = text.replace("ERROR:", "").strip()
    return (text[:90] + "…") if len(text) > 90 else (text or "Unknown error")
