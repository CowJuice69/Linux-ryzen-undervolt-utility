import tempfile
import unittest
from pathlib import Path

import config as cfg


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ryzen-undervolt.conf"

    def test_save_then_load_round_trip(self):
        cfg.save(-30, 8, self.path)
        self.assertEqual(cfg.load(self.path), (-30, 8))
        self.assertEqual(self.path.read_text(), "offset=-30\ncores=8\n")

    def test_missing_file_raises(self):
        with self.assertRaises(cfg.ConfigError):
            cfg.load(self.path)

    def test_invalid_content_raises(self):
        for text in (
            "offset=5\ncores=8\n",
            "offset=-31\ncores=8\n",
            "offset=-30\ncores=0\n",
            "offset=abc\ncores=8\n",
            "garbage\n",
            "offset=-30\n",
        ):
            self.path.write_text(text)
            with self.assertRaises(cfg.ConfigError):
                cfg.load(self.path)

    def test_comments_are_ignored(self):
        self.path.write_text("# comment\noffset=-25\ncores=6\n")
        self.assertEqual(cfg.load(self.path), (-25, 6))

    def test_save_rejects_invalid_values(self):
        with self.assertRaises(cfg.ConfigError):
            cfg.save(10, 8, self.path)
        with self.assertRaises(cfg.ConfigError):
            cfg.save(-30, 17, self.path)
        self.assertFalse(self.path.exists())

    def test_remove_is_idempotent(self):
        cfg.save(-30, 8, self.path)
        cfg.remove(self.path)
        self.assertFalse(self.path.exists())
        cfg.remove(self.path)


if __name__ == "__main__":
    unittest.main()
