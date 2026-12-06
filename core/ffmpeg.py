"""Locate FFmpeg (bundled first, then PATH)."""
from __future__ import annotations

import os
import shutil

from core.config import APP_DIR

FFMPEG_MISSING_MSG = (
    "FFmpeg not found - HD/4K merging and MP3 need it, and most YouTube videos "
    "no longer offer a single-file format, so many downloads will fail until it is installed."
)


def find_ffmpeg(app_dir: str = APP_DIR) -> str | None:
    """Return the directory holding ffmpeg, or None.

    Order: <app>/ffmpeg -> <app>/ffmpeg/bin -> <app> -> PATH.
    """
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    for folder in (os.path.join(app_dir, "ffmpeg"), os.path.join(app_dir, "ffmpeg", "bin"), app_dir):
        if os.path.isfile(os.path.join(folder, exe)):
            return folder
    on_path = shutil.which("ffmpeg")
    return os.path.dirname(on_path) if on_path else None
