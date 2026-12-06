import unittest

from core.naming import clean_video_title, escape_outtmpl, sanitize_filename


class CleanTitleTests(unittest.TestCase):
    def test_strips_leading_number_variants(self):
        for raw in ("5. How to place stock orders?", "5 - How to place stock orders?",
                    "5) How to place stock orders?", "5: How to place stock orders?"):
            self.assertEqual(clean_video_title(raw), "How to place stock orders?")

    def test_no_duplicate_numbering_when_prefixed(self):
        self.assertEqual(clean_video_title("12. Symbol guide", 12, numbered=True), "12 - Symbol guide")

    def test_number_only_title_is_kept(self):
        self.assertEqual(clean_video_title("2024"), "2024")

    def test_numbers_inside_title_untouched(self):
        self.assertEqual(clean_video_title("Top 10 tips"), "Top 10 tips")

    def test_empty_and_none(self):
        self.assertEqual(clean_video_title(None), "Untitled")
        self.assertEqual(clean_video_title("   "), "Untitled")

    def test_unnumbered_ignores_index(self):
        self.assertEqual(clean_video_title("1. A", 1, numbered=False), "A")


class SanitizeTests(unittest.TestCase):
    def test_illegal_chars_replaced(self):
        self.assertEqual(sanitize_filename('A: B?*<>|"/\\C'), "A_ B________C")

    def test_trailing_dots_and_spaces_removed(self):
        self.assertEqual(sanitize_filename("name. . "), "name")

    def test_reserved_names(self):
        self.assertEqual(sanitize_filename("CON"), "_CON")
        self.assertEqual(sanitize_filename("nul.txt"), "_nul.txt")

    def test_empty_becomes_untitled(self):
        self.assertEqual(sanitize_filename("???"), "___")
        self.assertEqual(sanitize_filename(""), "Untitled")
        self.assertEqual(sanitize_filename("..."), "Untitled")

    def test_length_capped(self):
        self.assertLessEqual(len(sanitize_filename("x" * 500)), 150)

    def test_escape_outtmpl(self):
        self.assertEqual(escape_outtmpl("100% sure"), "100%% sure")


if __name__ == "__main__":
    unittest.main()
