import os
import tempfile
import unittest
from unittest import mock

from core import ffmpeg
from core.downloader import build_download_opts, progress_percent
from core.metadata import parse_playlist_entries


class MetadataTests(unittest.TestCase):
    def test_entries_normalised(self):
        raw = [
            None,
            {"id": "aaaaaaaaaaa", "title": "A", "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa",
             "duration": 61.0, "channel": "Ch"},
            {"title": None, "url": "bbb"},
            {"title": "C", "webpage_url": "https://www.youtube.com/watch?v=ccc"},
        ]
        got = parse_playlist_entries(raw, "https://x")
        self.assertEqual(len(got), 3)
        self.assertEqual(got[0], {"title": "A", "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa",
                                  "duration": 61, "thumbnail": "https://i.ytimg.com/vi/aaaaaaaaaaa/mqdefault.jpg",
                                  "channel": "Ch"})
        self.assertEqual(got[1]["title"], "Untitled")
        self.assertEqual(got[1]["url"], "https://www.youtube.com/watch?v=bbb")
        self.assertIsNone(got[1]["duration"])
        self.assertEqual(got[2]["url"], "https://www.youtube.com/watch?v=ccc")


class ProgressTests(unittest.TestCase):
    def test_percent_from_bytes(self):
        self.assertEqual(progress_percent({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 200}), "25.0%")

    def test_percent_from_estimate_and_fallback(self):
        self.assertEqual(progress_percent({"status": "downloading", "downloaded_bytes": 1, "total_bytes_estimate": 4}), "25.0%")
        self.assertEqual(progress_percent({"status": "downloading", "_percent_str": " 12% "}), "12%")
        self.assertEqual(progress_percent({"status": "downloading"}), "...")

    def test_not_downloading(self):
        self.assertIsNone(progress_percent({"status": "finished"}))


class DownloadOptsTests(unittest.TestCase):
    def job(self, **kw):
        return {"name": "01 - How to place orders?", "url": "https://x", "res": "720p (HD MP4)", "subfolder": None, **kw}

    def test_playlist_folder_and_safe_name(self):
        opts, dest = build_download_opts(self.job(subfolder="FYERS: API?"), "C:\\out", "C:\\ff")
        self.assertEqual(dest, os.path.join("C:\\out", "FYERS_ API_"))
        self.assertTrue(opts["outtmpl"].endswith("01 - How to place orders_.%(ext)s"))
        self.assertEqual(opts["ffmpeg_location"], "C:\\ff")
        self.assertEqual(opts["merge_output_format"], "mp4")

    def test_percent_in_title_escaped(self):
        opts, _ = build_download_opts(self.job(name="100% Returns"), "C:\\out", None)
        self.assertIn("100%% Returns.%(ext)s", opts["outtmpl"])
        self.assertNotIn("ffmpeg_location", opts)

    def test_single_video_goes_to_root(self):
        _, dest = build_download_opts(self.job(), "C:\\out", None)
        self.assertEqual(dest, "C:\\out")

    def test_progress_hook_reports(self):
        seen = []
        opts, _ = build_download_opts(self.job(), "C:\\out", None, on_progress=seen.append)
        opts["progress_hooks"][0]({"status": "downloading", "downloaded_bytes": 1, "total_bytes": 2})
        opts["progress_hooks"][0]({"status": "finished"})
        self.assertEqual(seen, ["50.0%"])

    def test_mp3_without_ffmpeg_raises(self):
        with self.assertRaises(RuntimeError):
            build_download_opts(self.job(res="Audio Only (MP3)"), "C:\\out", None)


class FfmpegTests(unittest.TestCase):
    def test_finds_bundled(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "ffmpeg"))
            exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
            open(os.path.join(d, "ffmpeg", exe), "w").close()
            self.assertEqual(ffmpeg.find_ffmpeg(d), os.path.join(d, "ffmpeg"))

    def test_falls_back_to_path_then_none(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch("core.ffmpeg.shutil.which", return_value="C:\\tools\\ffmpeg.exe"):
                self.assertEqual(ffmpeg.find_ffmpeg(d), "C:\\tools")
            with mock.patch("core.ffmpeg.shutil.which", return_value=None):
                self.assertIsNone(ffmpeg.find_ffmpeg(d))


if __name__ == "__main__":
    unittest.main()
