"""yt-dlp inspection of video and playlist URLs."""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field

import yt_dlp

from core.formats import extract_resolutions_from_info
from core.naming import clean_video_title


class InspectError(Exception):
    """Raised when a URL cannot be inspected (message is user-readable)."""


@dataclass
class InspectResult:
    title: str
    entries: list[dict] = field(default_factory=list)  # see parse_playlist_entries
    is_playlist: bool = False
    resolutions: list[str] = field(default_factory=list)
    channel: str = ""
    thumbnail: str | None = None
    duration: int | None = None  # seconds (single video only)
    source_url: str = ""


class _SilentLogger:
    """Keeps yt-dlp quiet (no console spam / no console in a windowed app); errors still raise."""

    def debug(self, msg: str) -> None: ...
    def info(self, msg: str) -> None: ...
    def warning(self, msg: str) -> None: ...
    def error(self, msg: str) -> None: ...


def base_ydl_opts() -> dict:
    """Options shared by every yt-dlp call.

    yt-dlp only enables Deno by default and YouTube extraction needs a JS
    runtime, so use Node.js when it is installed.
    """
    opts: dict = {"quiet": True, "no_warnings": True, "noprogress": True,
                  "logger": _SilentLogger(), "socket_timeout": 15}
    node = shutil.which("node")
    if node:
        opts["js_runtimes"] = {"node": {"path": node}}
    return opts


def thumbnail_for(entry: dict) -> str | None:
    """Best-effort thumbnail URL for a (flat) yt-dlp entry."""
    vid = entry.get("id")
    if vid and len(str(vid)) == 11:
        return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
    thumbs = entry.get("thumbnails") or []
    if thumbs and isinstance(thumbs[-1], dict):
        return thumbs[-1].get("url")
    return entry.get("thumbnail")


def parse_playlist_entries(raw_entries, fallback_url: str) -> list[dict]:
    """Normalise flat playlist entries; skips empties.

    Each entry: {"title", "url", "duration" (s or None), "thumbnail", "channel"}.
    """
    entries = []
    for e in raw_entries:
        if not e:
            continue
        item_url = e.get("url") or e.get("webpage_url") or fallback_url
        if isinstance(item_url, str) and not item_url.startswith("http"):
            item_url = f"https://www.youtube.com/watch?v={item_url}"
        duration = e.get("duration")
        entries.append({
            "title": e.get("title") or "Untitled",
            "url": item_url,
            "duration": int(duration) if isinstance(duration, (int, float)) else None,
            "thumbnail": thumbnail_for(e),
            "channel": e.get("channel") or e.get("uploader") or "",
        })
    return entries


def inspect_url(url: str) -> InspectResult:
    """Fetch metadata for a video or playlist URL. Blocking: call from a worker thread."""
    try:
        with yt_dlp.YoutubeDL({**base_ydl_opts(), "extract_flat": "in_playlist"}) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise InspectError(str(exc)) from exc

    if not info:
        raise InspectError("Could not read info from URL.")

    raw_entries = info.get("entries")
    if raw_entries is None:
        title = clean_video_title(info.get("title") or url)
        channel = info.get("channel") or info.get("uploader") or ""
        duration = info.get("duration")
        thumb = thumbnail_for(info)
        return InspectResult(
            title=title,
            entries=[{
                "title": title,
                "url": info.get("webpage_url") or url,
                "duration": int(duration) if isinstance(duration, (int, float)) else None,
                "thumbnail": thumb,
                "channel": channel,
            }],
            is_playlist=False,
            resolutions=extract_resolutions_from_info(info),
            channel=channel,
            thumbnail=thumb,
            duration=int(duration) if isinstance(duration, (int, float)) else None,
            source_url=url,
        )

    entries = parse_playlist_entries(raw_entries, url)
    resolutions: list[str] = []
    if entries:
        # Probe the first video to show available resolutions up front
        try:
            with yt_dlp.YoutubeDL(base_ydl_opts()) as ydl:
                sample = ydl.extract_info(entries[0]["url"], download=False)
            if isinstance(sample, dict):
                resolutions = extract_resolutions_from_info(sample)
        except Exception:
            pass
    return InspectResult(
        title=clean_video_title(info.get("title") or "Playlist"),
        entries=entries,
        is_playlist=True,
        resolutions=resolutions,
        channel=info.get("channel") or info.get("uploader") or "",
        thumbnail=(entries[0]["thumbnail"] if entries else None),
        source_url=url,
    )
