"""Map UI quality choices to yt-dlp format settings, and label detected resolutions."""
from __future__ import annotations

import re

from core.config import AUDIO_ONLY, BEST_VIDEO

_HEIGHT = re.compile(r"^(\d+)p")

# MP4 that plays everywhere: keep the requested resolution, then prefer H.264 video + AAC audio.
# (yt-dlp's default would pick AV1/Opus, which many Windows PCs and players cannot decode.
# 4K exists only as VP9/AV1, so those still fall back automatically.)
COMPAT_SORT = ["res", "vcodec:h264", "acodec:aac"]


def format_for_resolution(choice: str, has_ffmpeg: bool = True) -> dict:
    """Return yt-dlp options (format, merge_output_format, postprocessors) for a UI choice."""
    height = int(m.group(1)) if (m := _HEIGHT.match(choice)) else None

    if not has_ffmpeg:
        if choice == AUDIO_ONLY:
            raise RuntimeError("MP3 needs FFmpeg (not found)")
        # Single pre-merged file only: no FFmpeg merge possible
        return {"format": f"b[height<={height}]/b" if height else "b", "postprocessors": []}

    if choice == AUDIO_ONLY:
        return {
            "format": "ba/b",
            "postprocessors": [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
            ],
        }
    if choice != BEST_VIDEO and height:
        return {
            "format": f"bv*[height<={height}]+ba/b[height<={height}]/b",
            "merge_output_format": "mp4",
            "postprocessors": [],
            "format_sort": COMPAT_SORT,
        }
    return {"format": "bv*+ba/b", "merge_output_format": "mp4", "postprocessors": [], "format_sort": COMPAT_SORT}


def extract_resolutions_from_info(info: dict) -> list[str]:
    """Labels like '1080p (FHD)' for every video height in info['formats'], best first."""
    heights: set[int] = set()
    for f in info.get("formats") or []:
        if not isinstance(f, dict):
            continue
        h = f.get("height")
        vcodec = f.get("vcodec")
        if vcodec and vcodec != "none" and isinstance(h, int) and h > 0:
            heights.add(h)

    labels = []
    for h in sorted(heights, reverse=True):
        tag = "4K" if h >= 2160 else "2K" if h >= 1440 else "FHD" if h == 1080 else "HD" if h == 720 else ""
        labels.append(f"{h}p ({tag})" if tag else f"{h}p")
    return labels
