import tempfile
import unittest
from pathlib import Path

from budget_planner.web.icons import (
    MAX_ICON_BYTES,
    check_upload,
    delete_icon,
    detect_kind,
    is_icon_name,
    save_icon,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
JPG = b"\xff\xd8\xff\xe0" + b"0" * 20
GIF = b"GIF89a" + b"0" * 20
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 20


class TestDetectKind(unittest.TestCase):
    def test_each_allowed_picture_type_is_recognised_by_its_bytes(self):
        self.assertEqual(detect_kind(PNG), "png")
        self.assertEqual(detect_kind(JPG), "jpg")
        self.assertEqual(detect_kind(GIF), "gif")
        self.assertEqual(detect_kind(WEBP), "webp")

    def test_svg_and_html_are_not_pictures(self):
        self.assertIsNone(detect_kind(b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'))
        self.assertIsNone(detect_kind(b"<html><script>alert(1)</script>"))

    def test_riff_that_is_not_webp_is_refused(self):
        self.assertIsNone(detect_kind(b"RIFF\x00\x00\x00\x00WAVE" + b"0" * 8))

    def test_nothing_is_not_a_picture(self):
        self.assertIsNone(detect_kind(b""))


class TestCheckUpload(unittest.TestCase):
    def test_a_good_picture_has_no_problem(self):
        self.assertEqual(check_upload(PNG), ("png", None))

    def test_an_empty_file_is_refused(self):
        self.assertEqual(check_upload(b"")[1], "that file is empty")

    def test_a_picture_over_the_limit_is_refused(self):
        kind, problem = check_upload(PNG + b"0" * MAX_ICON_BYTES)

        self.assertIsNone(kind)
        self.assertIn("bigger than 256 KB", problem)

    def test_a_picture_exactly_at_the_limit_is_accepted(self):
        data = PNG + b"0" * (MAX_ICON_BYTES - len(PNG))

        self.assertEqual(check_upload(data), ("png", None))

    def test_something_that_is_not_a_picture_is_refused(self):
        self.assertIn("PNG, JPEG, GIF or WebP", check_upload(b"hello world")[1])


class TestSaveAndDelete(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.dir = Path(self.folder.name) / "icons"

    def test_saving_creates_the_folder_and_a_safe_generated_name(self):
        name = save_icon(self.dir, PNG, "png")

        self.assertTrue(is_icon_name(name))
        self.assertEqual((self.dir / name).read_bytes(), PNG)

    def test_each_save_gets_a_new_name(self):
        self.assertNotEqual(save_icon(self.dir, PNG, "png"), save_icon(self.dir, PNG, "png"))

    def test_no_temporary_file_is_left_behind(self):
        save_icon(self.dir, PNG, "png")

        self.assertEqual(len(list(self.dir.iterdir())), 1)

    def test_delete_removes_the_file(self):
        name = save_icon(self.dir, PNG, "png")

        delete_icon(self.dir, name)

        self.assertFalse((self.dir / name).exists())

    def test_deleting_a_missing_or_blank_icon_is_fine(self):
        delete_icon(self.dir, None)
        delete_icon(self.dir, "")
        delete_icon(self.dir, "11111111-1111-4111-8111-111111111111.png")

    def test_a_name_that_could_climb_out_of_the_folder_is_never_deleted(self):
        victim = Path(self.folder.name) / "victim.txt"
        victim.write_text("keep")

        delete_icon(self.dir, "../victim.txt")

        self.assertTrue(victim.exists())


class TestIconName(unittest.TestCase):
    def test_only_generated_names_are_valid(self):
        self.assertTrue(is_icon_name("11111111-1111-4111-8111-111111111111.png"))
        for bad in ["", "x.png", "../a.png", "11111111-1111-4111-8111-111111111111.svg",
                    "11111111-1111-4111-8111-111111111111.png/x", "/etc/passwd"]:
            with self.subTest(bad=bad):
                self.assertFalse(is_icon_name(bad))


if __name__ == "__main__":
    unittest.main()
