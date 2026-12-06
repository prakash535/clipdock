"""Background thumbnail loading + a generated app logo (Pillow only, no asset files)."""
from __future__ import annotations

import io
import queue
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageDraw

from ui import theme

_MAX_CACHE = 600


def _rounded(img: Image.Image, radius: int) -> Image.Image:
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *img.size), radius=radius, fill=255)
    img.putalpha(mask)
    return img


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    """Resize and centre-crop to exactly w x h."""
    scale = max(w / img.width, h / img.height)
    img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def make_logo(size: int = 64) -> Image.Image:
    """Indigo->violet rounded square with a download arrow."""
    s = size * 4
    grad = Image.new("RGB", (s, s))
    px = grad.load()
    c1 = [int(theme.ACCENT[i:i + 2], 16) for i in (1, 3, 5)]
    c2 = [int(theme.VIOLET[i:i + 2], 16) for i in (1, 3, 5)]
    for y in range(s):
        for x in range(0, s, 4):
            t = (x + y) / (2 * s)
            col = tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))
            for k in range(4):
                px[x + k, y] = col
    img = _rounded(grad, int(s * 0.26))
    d = ImageDraw.Draw(img)
    w = int(s * 0.09)
    cx = s // 2
    d.line((cx, s * 0.26, cx, s * 0.58), fill="white", width=w)
    d.line((cx - s * 0.16, s * 0.44, cx, s * 0.60), fill="white", width=w)
    d.line((cx + s * 0.16, s * 0.44, cx, s * 0.60), fill="white", width=w)
    d.line((s * 0.28, s * 0.74, s * 0.72, s * 0.74), fill="white", width=w)
    for x, y in ((cx, s * 0.26), (s * 0.28, s * 0.74), (s * 0.72, s * 0.74)):
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill="white")
    return img.resize((size, size), Image.LANCZOS)


class ThumbLoader:
    """Fetches thumbnails on a small thread pool; results are delivered on the UI thread via pump()."""

    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="thumb")
        self._results: "queue.Queue[tuple]" = queue.Queue()
        self._cache: dict[tuple, ctk.CTkImage] = {}
        self._waiting: dict[tuple, list[Callable]] = {}
        self._placeholders: dict[tuple, ctk.CTkImage] = {}

    def placeholder(self, size: tuple[int, int], radius: int) -> ctk.CTkImage:
        key = (size, radius)
        if key not in self._placeholders:
            img = _rounded(Image.new("RGB", (size[0] * 2, size[1] * 2), theme.SURFACE_3), radius * 2)
            self._placeholders[key] = ctk.CTkImage(img, size=size)
        return self._placeholders[key]

    def request(self, url: str | None, size: tuple[int, int], radius: int, callback: Callable) -> None:
        """callback(CTkImage) is invoked on the UI thread (immediately if cached)."""
        if not url:
            return
        key = (url, size, radius)
        if key in self._cache:
            callback(self._cache[key])
            return
        if key in self._waiting:
            self._waiting[key].append(callback)
            return
        self._waiting[key] = [callback]
        self._pool.submit(self._fetch, key)

    def _fetch(self, key: tuple) -> None:
        url, size, radius = key
        try:
            with urllib.request.urlopen(url, timeout=8) as r:  # noqa: S310 - https thumbnail URLs
                raw = r.read()
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            img = _rounded(_cover(img, size[0] * 2, size[1] * 2), radius * 2)
            self._results.put((key, img))
        except Exception:
            self._results.put((key, None))

    def pump(self) -> None:
        """Drain finished downloads. Call regularly from the UI thread."""
        for _ in range(20):
            try:
                key, img = self._results.get_nowait()
            except queue.Empty:
                return
            callbacks = self._waiting.pop(key, [])
            if img is None:
                continue
            if len(self._cache) > _MAX_CACHE:
                self._cache.clear()
            ci = ctk.CTkImage(img, size=key[1])
            self._cache[key] = ci
            for cb in callbacks:
                try:
                    cb(ci)
                except Exception:  # widget already destroyed
                    pass
