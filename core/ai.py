"""AI-powered transcript fetching and summarization.

Supports both Anthropic (Claude) and OpenAI (GPT) as backends.
API keys are stored in user settings and never hard-coded.
"""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import yt_dlp


class AIError(Exception):
    """Raised when transcript fetch or summarization fails."""


# ---------------------------------------------------------------------------
# Transcript fetching
# ---------------------------------------------------------------------------

def _strip_vtt(text: str) -> str:
    """Strip VTT/SRT markup, deduplicate repeated lines, return plain text."""
    # Remove VTT header and timestamps
    text = re.sub(r"WEBVTT.*?\n\n", "", text, flags=re.DOTALL)
    text = re.sub(r"\d{2}:\d{2}[\d:,.]+\s*-->\s*\d{2}:\d{2}[\d:,.]+[^\n]*\n", "", text)
    text = re.sub(r"<[^>]+>", "", text)          # remove inline tags
    text = re.sub(r"\{[^}]+\}", "", text)         # remove style blocks
    # Deduplicate consecutive identical lines (yt-dlp repeats partial captions)
    lines, prev = [], None
    for line in text.splitlines():
        line = line.strip()
        if line and line != prev:
            lines.append(line)
            prev = line
    return " ".join(lines)


def fetch_transcript(url: str, timeout: int = 30) -> str:
    """Download auto-generated subtitles for *url* and return plain text.

    Uses yt-dlp with skip_download so no video bytes are transferred.
    Raises AIError if no English transcript is available.
    """
    with tempfile.TemporaryDirectory() as tmp:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "writeautomaticsub": True,
            "writesubtitles": True,
            "subtitleslangs": ["en", "en-US", "en-GB"],
            "subtitlesformat": "vtt",
            "outtmpl": os.path.join(tmp, "sub"),
            "socket_timeout": timeout,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except Exception as exc:
            raise AIError(f"Could not fetch transcript: {exc}") from exc

        # Find the downloaded .vtt file
        vtt_files = list(Path(tmp).glob("*.vtt"))
        if not vtt_files:
            raise AIError("No English subtitles/transcript available for this video.")

        raw = vtt_files[0].read_text(encoding="utf-8", errors="ignore")
        text = _strip_vtt(raw)
        if len(text.split()) < 20:
            raise AIError("Transcript too short or empty.")

        # Trim to ~8 000 tokens (~32 000 chars) so we stay within model limits
        return text[:32_000]


# ---------------------------------------------------------------------------
# Summarization
# ---------------------------------------------------------------------------

_PROMPT = (
    "You are a helpful assistant that summarizes YouTube video transcripts.\n\n"
    "Given the transcript below, provide:\n"
    "1. A one-sentence TL;DR\n"
    "2. 4–6 key bullet points covering the main ideas\n"
    "3. Any action items or takeaways for the viewer\n\n"
    "Be concise and specific. Do not pad the response.\n\n"
    "TRANSCRIPT:\n{transcript}"
)


def summarize_claude(transcript: str, api_key: str, model: str = "claude-haiku-5-5") -> str:
    """Summarize *transcript* using the Anthropic Claude API."""
    try:
        import anthropic
    except ImportError:
        raise AIError("anthropic package not installed. Run: pip install anthropic")

    try:
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model=model,
            max_tokens=1024,
            messages=[{"role": "user", "content": _PROMPT.format(transcript=transcript)}],
        )
        return msg.content[0].text.strip()
    except Exception as exc:
        raise AIError(f"Claude API error: {exc}") from exc


def summarize_openai(transcript: str, api_key: str, model: str = "gpt-4o-mini") -> str:
    """Summarize *transcript* using the OpenAI API."""
    try:
        from openai import OpenAI
    except ImportError:
        raise AIError("openai package not installed. Run: pip install openai")

    try:
        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model=model,
            max_tokens=1024,
            messages=[{"role": "user", "content": _PROMPT.format(transcript=transcript)}],
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        raise AIError(f"OpenAI API error: {exc}") from exc


def summarize(transcript: str, provider: str, api_key: str) -> str:
    """Route to the right backend. *provider* is 'claude' or 'openai'."""
    if not api_key:
        raise AIError("No API key configured. Add one in Settings → AI.")
    if provider == "claude":
        return summarize_claude(transcript, api_key)
    if provider == "openai":
        return summarize_openai(transcript, api_key)
    raise AIError(f"Unknown AI provider: {provider!r}")
