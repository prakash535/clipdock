"""Single-item download via yt-dlp. Blocking: call from a worker thread."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Callable

import yt_dlp
from yt_dlp.utils import DownloadCancelled

from core.formats import format_for_resolution
from core.metadata import base_ydl_opts
from core.naming import escape_outtmpl, sanitize_filename


@dataclass
class Progress:
    percent: float  # 0..100 across all streams of the item
    speed: float | None  # bytes/s
    eta: int | None  # seconds
    finalizing: bool = False  # all streams downloaded, merging / converting


def progress_percent(d: dict) -> str | None:
    """Percent string from a yt-dlp progress dict, or None when not downloading."""
    if d.get("status") != "downloading":
        return None
    total = d.get("total_bytes") or d.get("total_bytes_estimate")
    done = d.get("downloaded_bytes", 0)
    if total:
        return f"{(done / total) * 100:.1f}%"
    return (d.get("_percent_str") or "...").strip()


class ProgressTracker:
    """Turns yt-dlp hook dicts into overall progress (video+audio count as two streams)."""

    def __init__(self) -> None:
        self.streams_done = 0

    def update(self, d: dict) -> Progress | None:
        info = d.get("info_dict") or {}
        n = max(1, len(info.get("requested_formats") or []))
        status = d.get("status")
        if status == "finished":
            self.streams_done += 1
            return Progress(min(100.0, self.streams_done / n * 100), None, None, self.streams_done >= n)
        if status != "downloading":
            return None
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        frac = (d.get("downloaded_bytes", 0) / total) if total else 0.0
        overall = min(99.9, (self.streams_done + min(frac, 1.0)) / n * 100)
        speed = d.get("speed")
        eta = d.get("eta")
        return Progress(overall, float(speed) if speed else None, int(eta) if eta is not None else None)


def build_download_opts(
    job: dict,
    out_dir: str,
    ffmpeg_dir: str | None,
    on_progress: Callable[[str], None] | None = None,
    on_info: Callable[[Progress], None] | None = None,
    cancel: threading.Event | None = None,
    download_subtitles: bool = False,
) -> tuple[dict, str]:
    """Return (yt-dlp options, destination folder) for a queue job."""
    cfg = format_for_resolution(job["res"], has_ffmpeg=ffmpeg_dir is not None)
    sub = job.get("subfolder")
    dest = os.path.join(out_dir, sanitize_filename(sub)) if sub else out_dir
    name = escape_outtmpl(sanitize_filename(job["name"]))
    tracker = ProgressTracker()

    def hook(d: dict) -> None:
        if cancel is not None and cancel.is_set():
            raise DownloadCancelled("Stopped by user")
        pct = progress_percent(d)
        if pct is not None and on_progress:
            on_progress(pct)
        if on_info:
            prog = tracker.update(d)
            if prog is not None:
                on_info(prog)

    opts = {
        **base_ydl_opts(),
        "format": cfg["format"],
        "outtmpl": os.path.join(dest, f"{name}.%(ext)s"),
        "noplaylist": True,
        "progress_hooks": [hook],
        # parallel-safe: each download gets its own temp dir via outtmpl
        "concurrent_fragment_downloads": 4,
    }
    if ffmpeg_dir:
        opts["ffmpeg_location"] = ffmpeg_dir
    if cfg.get("format_sort"):
        opts["format_sort"] = cfg["format_sort"]
    if "merge_output_format" in cfg:
        opts["merge_output_format"] = cfg["merge_output_format"]
    if cfg.get("postprocessors"):
        opts["postprocessors"] = cfg["postprocessors"]
    if download_subtitles and ffmpeg_dir:
        opts.update({
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en", "en-US"],
            "subtitlesformat": "srt",
        })
    return opts, dest


def download_one(
    job: dict,
    out_dir: str,
    ffmpeg_dir: str | None,
    on_progress: Callable[[str], None] | None = None,
    on_info: Callable[[Progress], None] | None = None,
    cancel: threading.Event | None = None,
    download_subtitles: bool = False,
) -> str:
    """Download one job. Returns the destination folder. Raises DownloadCancelled if stopped."""
    opts, dest = build_download_opts(job, out_dir, ffmpeg_dir, on_progress, on_info, cancel, download_subtitles)
    os.makedirs(dest, exist_ok=True)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([job["url"]])
    return dest
