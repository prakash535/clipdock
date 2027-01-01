# ClipDock

A fast, parallel YouTube downloader with a modern dark-mode UI built in Python.

![ClipDock — 3 parallel downloads in progress](docs/screenshot-queue.jpg)

![ClipDock — All done](docs/screenshot-complete.jpg)

![ClipDock — AI Settings (Claude / OpenAI)](docs/screenshot-ai-settings.jpg)

## Features

- **✦ AI Transcript Summary** — click "Summarize" on any completed download to get a Claude or GPT-powered bullet-point summary of the video's transcript — perfect for quickly extracting value from long lectures or tutorials
- **Parallel downloads** — run up to 5 concurrent downloads at once
- **Quality presets** — Best, 1080p, 720p, 480p, 360p, Audio Only (MP3)
- **Playlist support** — inspect any YouTube playlist, pick individual videos or select all
- **Subtitle download** — fetch English SRT subtitles alongside the video (requires FFmpeg)
- **Progress tracking** — animated progress bars with real-time speed and ETA
- **Persistent settings** — remembers your output folder, quality, and worker count
- **Download history** — recent downloads listed on the home screen
- **Retry on failure** — one-click retry for any failed job
- **Thumbnail previews** — loaded asynchronously, never blocks the UI

## Requirements

| Dependency | Version |
|---|---|
| Python | 3.10+ |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 2026.x |
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) | 6.x |
| [Pillow](https://python-pillow.org/) | 10.x |
| [anthropic](https://github.com/anthropics/anthropic-sdk-python) *(optional)* | 0.30+ |
| [openai](https://github.com/openai/openai-python) *(optional)* | 1.30+ |
| FFmpeg (optional) | any recent |

FFmpeg is required only for MP3 output and subtitle downloads. Place the `ffmpeg.exe` and `ffprobe.exe` binaries in a `ffmpeg/` folder inside the project, or install them system-wide.

## Install

### Windows — one-liner (recommended)

Open **PowerShell** and run:

```powershell
iwr -useb https://raw.githubusercontent.com/prakash535/clipdock/master/install.ps1 | iex
```

This downloads the latest `ClipDock.exe` from GitHub Releases, puts it in `%LOCALAPPDATA%\ClipDock\`, and adds it to your PATH. No Python needed.

### Download manually

Grab the latest `ClipDock.exe` from the [Releases page](https://github.com/prakash535/clipdock/releases/latest) and run it — no installation required.

### From source (Python 3.10+)

```bash
git clone https://github.com/prakash535/clipdock.git
cd clipdock
pip install yt-dlp customtkinter pillow anthropic openai
python main.py
```

> **FFmpeg** is optional — required only for MP3 and subtitle downloads. Place `ffmpeg.exe` + `ffprobe.exe` in a `ffmpeg/` folder inside the project, or install them system-wide.

### Build your own exe

```bash
pip install pyinstaller
pyinstaller clipdock.spec --clean
# output: dist/ClipDock.exe
```

## Usage

1. Paste a YouTube video or playlist URL on the home screen
2. Select quality and videos in the picker
3. Click **Download** — videos go straight to the queue
4. Adjust the **Parallel downloads** slider (1–5) in the queue footer
5. Click **Start** to begin downloading

## Project Structure

```
clipdock/
├── main.py                  # Entry point
├── core/
│   ├── config.py            # Quality presets and constants
│   ├── downloader.py        # yt-dlp download wrapper
│   ├── formats.py           # Format resolution extraction
│   ├── formatting.py        # Speed/ETA/duration formatters
│   ├── jobs.py              # DownloadManager + parallel worker pool
│   ├── metadata.py          # URL inspection (yt-dlp)
│   ├── naming.py            # Title cleaning and playlist numbering
│   └── store.py             # JSON settings and history persistence
├── ui/
│   ├── app.py               # Main window, navigation, event pump
│   ├── anim.py              # Tween animation helper
│   ├── theme.py             # Colours, fonts, icons
│   ├── thumbs.py            # Async thumbnail loader
│   ├── widgets.py           # Shared UI components (Pill, Toast, …)
│   └── screens/
│       ├── dashboard.py     # Home screen (URL input, history)
│       ├── picker.py        # Video/quality selection
│       ├── queue.py         # Download queue with progress cards
│       └── complete.py      # Completion summary
└── tests/                   # Unit tests (pytest)
```

## How Parallel Downloads Work

`DownloadManager` spawns up to `max_workers` threads. Each thread atomically claims the next `PENDING` job under a lock, runs yt-dlp, then claims the next — no job is ever picked twice. The active-thread count is tracked separately so a single `finished` event fires only when every worker is done.

```
Queue: [A, B, C, D, E]   max_workers=3

Worker-1 → claims A → downloads A → claims D → downloads D → done
Worker-2 → claims B → downloads B → claims E → downloads E → done
Worker-3 → claims C → downloads C → done
                                              └─ fires "finished"
```

## Running Tests

```bash
python -m pip install pytest "yt-dlp>=2024.1.0"
python -m pytest tests/ -v
```

The tests cover the download manager, format extraction, metadata parsing, naming, store persistence, and progress tracking. GitHub Actions runs them on Windows with Python 3.10 and 3.12 for each pull request and push to `master`.

## AI Summary

Click the **✦ Summarize** button on any completed download to get an instant AI-generated summary of the video transcript. Supports:

- **Claude** (Anthropic) — `claude-haiku-5-5` by default
- **OpenAI GPT** — `gpt-4o-mini` by default

Go to **⚙ AI** in the nav bar, enter your API key, and choose your preferred provider. Keys are stored locally in your settings file and are only ever sent to the provider's own API.

Get a free Claude key at [console.anthropic.com](https://console.anthropic.com) · OpenAI key at [platform.openai.com](https://platform.openai.com).

## Settings

Settings are saved to `%APPDATA%\YTDownloader\settings.json`.

| Setting | Default | Description |
|---|---|---|
| `out_dir` | `Downloads\MediaDownloader` | Output folder |
| `resolution` | `Best Video (MP4)` | Last-used quality preset |
| `max_workers` | `3` | Parallel download threads (1–5) |
| `download_subtitles` | `false` | Auto-fetch English SRT subtitles |
| `ai_provider` | `claude` | AI backend: `claude` or `openai` |
| `ai_api_key` | *(empty)* | Your API key (stored locally) |

## License

MIT
