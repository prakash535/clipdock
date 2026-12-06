import unittest

from core.config import RESOLUTION_OPTIONS
from core.formats import extract_resolutions_from_info, format_for_resolution


class FormatTests(unittest.TestCase):
    def test_every_ui_option_maps(self):
        for choice in RESOLUTION_OPTIONS:
            cfg = format_for_resolution(choice, True)
            self.assertIn("format", cfg)

    def test_best_video(self):
        cfg = format_for_resolution("Best Video (MP4)")
        self.assertEqual(cfg["format"], "bv*+ba/b")
        self.assertEqual(cfg["merge_output_format"], "mp4")

    def test_height_capped(self):
        self.assertEqual(
            format_for_resolution("720p (HD MP4)")["format"],
            "bv*[height<=720]+ba/b[height<=720]/b",
        )
        self.assertIn("height<=2160", format_for_resolution("2160p (4K MP4)")["format"])

    def test_video_prefers_h264_aac_for_compatibility(self):
        for choice in ("Best Video (MP4)", "1080p (Full HD MP4)", "360p (MP4)"):
            self.assertEqual(format_for_resolution(choice)["format_sort"], ["res", "vcodec:h264", "acodec:aac"])
        self.assertNotIn("format_sort", format_for_resolution("Audio Only (MP3)"))

    def test_mp3_postprocessor(self):
        pp = format_for_resolution("Audio Only (MP3)")["postprocessors"][0]
        self.assertEqual((pp["key"], pp["preferredcodec"]), ("FFmpegExtractAudio", "mp3"))

    def test_no_ffmpeg_video_uses_single_file(self):
        cfg = format_for_resolution("1080p (Full HD MP4)", has_ffmpeg=False)
        self.assertEqual(cfg["format"], "b[height<=1080]/b")
        self.assertNotIn("merge_output_format", cfg)
        self.assertEqual(format_for_resolution("Best Video (MP4)", False)["format"], "b")

    def test_no_ffmpeg_mp3_raises(self):
        with self.assertRaises(RuntimeError):
            format_for_resolution("Audio Only (MP3)", has_ffmpeg=False)


class ResolutionLabelTests(unittest.TestCase):
    def test_labels_sorted_with_tags(self):
        info = {"formats": [
            {"vcodec": "avc1", "height": 144}, {"vcodec": "vp9", "height": 2160},
            {"vcodec": "avc1", "height": 1080}, {"vcodec": "avc1", "height": 720},
            {"vcodec": "vp9", "height": 1440}, {"vcodec": "avc1", "height": 1080},
        ]}
        self.assertEqual(
            extract_resolutions_from_info(info),
            ["2160p (4K)", "1440p (2K)", "1080p (FHD)", "720p (HD)", "144p"],
        )

    def test_ignores_audio_and_bad_entries(self):
        info = {"formats": [{"vcodec": "none", "height": 1080}, {"vcodec": "avc1"}, "junk", None,
                            {"vcodec": "avc1", "height": "720"}]}
        self.assertEqual(extract_resolutions_from_info(info), [])

    def test_missing_formats(self):
        self.assertEqual(extract_resolutions_from_info({}), [])


if __name__ == "__main__":
    unittest.main()
