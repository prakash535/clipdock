"""Application-wide constants and paths."""
from __future__ import annotations

import os

# Project root (the folder that contains core/ and ffmpeg/)
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_OUT_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "MediaDownloader")

AUDIO_ONLY = "Audio Only (MP3)"
BEST_VIDEO = "Best Video (MP4)"

RESOLUTION_OPTIONS = [
    BEST_VIDEO,
    "2160p (4K MP4)",
    "1440p (2K MP4)",
    "1080p (Full HD MP4)",
    "720p (HD MP4)",
    "480p (MP4)",
    "360p (MP4)",
    AUDIO_ONLY,
]
