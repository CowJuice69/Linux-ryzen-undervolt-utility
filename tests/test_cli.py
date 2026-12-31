import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import cli


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["ryzen-undervolt", *argv]), \
             redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                cli.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue(), stderr.getvalue()

    def test_set_rejects_non_negative_offset(self):
        for value in ("0", "5"):
            code, _, err = self.run_cli("set", value)
            self.assertEqual(code, 1)
            self.assertIn("offset must be between", err)

    def test_set_rejects_too_low_offset(self):
        code, _, err = self.run_cli("set", "-31")
        self.assertEqual(code, 1)
        self.assertIn("offset must be between", err)

    def test_show_without_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.conf"
            with mock.patch.object(cli, "CONFIG_FILE", missing):
                code, out, _ = self.run_cli("show")
        self.assertEqual(code, 0)
        self.assertIn("no config saved yet", out)

    def test_no_command_prints_help(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("usage:", out)

    def test_set_uses_detected_cores_and_saves(self):
        info = mock.Mock(family=25, model=33, cores=6, codename="Vermeer", support="supported",
                         description="Vermeer (family 0x19, model 0x21)")
        results = [{"core": c, "requested": -30, "actual": -30, "ok": True, "error": None} for c in range(6)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ryzen-undervolt.conf"
            with mock.patch.object(cli, "CONFIG_FILE", path), \
                 mock.patch("config.CONFIG_FILE", path), \
                 mock.patch.object(cli, "is_root", return_value=True), \
                 mock.patch.object(cli, "driver_loaded", return_value=True), \
                 mock.patch.object(cli, "detect_cpu", return_value=info), \
                 mock.patch.object(cli, "apply_offset", return_value=results) as apply, \
                 mock.patch.object(cli, "save", wraps=cli.save) as save:
                code, out, _ = self.run_cli("set", "-30", "--force")
            self.assertEqual(code, 0)
            apply.assert_called_once_with(-30, 6, 6)
            save.assert_called_once_with(-30, 6, path)
            self.assertEqual(path.read_text(), "offset=-30\ncores=6\n")
            self.assertIn("[6/6 cores OK]", out)

    def test_set_does_not_save_when_every_core_fails(self):
        info = mock.Mock(family=25, model=33, cores=6, codename="Vermeer", support="supported",
                         description="Vermeer (family 0x19, model 0x21)")
        results = [{"core": c, "requested": -20, "actual": None, "ok": False, "error": "boom"} for c in range(6)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ryzen-undervolt.conf"
            with mock.patch.object(cli, "CONFIG_FILE", path), \
                 mock.patch.object(cli, "is_root", return_value=True), \
                 mock.patch.object(cli, "driver_loaded", return_value=True), \
                 mock.patch.object(cli, "detect_cpu", return_value=info), \
                 mock.patch.object(cli, "apply_offset", return_value=results):
                code, _, err = self.run_cli("set", "-20")
            self.assertEqual(code, 1)
            self.assertIn("config was not saved", err)
            self.assertFalse(path.exists())

    def test_set_rejects_more_cores_than_detected(self):
        info = mock.Mock(family=25, model=33, cores=6, codename="Vermeer", support="supported",
                         description="Vermeer (family 0x19, model 0x21)")
        with mock.patch.object(cli, "is_root", return_value=True), \
             mock.patch.object(cli, "driver_loaded", return_value=True), \
             mock.patch.object(cli, "detect_cpu", return_value=info):
            code, _, err = self.run_cli("set", "-30", "-c", "8")
        self.assertEqual(code, 1)
        self.assertIn("cores must be between 1 and 6", err)

    def test_unsupported_cpu_requires_force(self):
        info = mock.Mock(family=23, model=113, cores=8, codename="Matisse", support="unsupported",
                         description="Matisse (family 0x17, model 0x71)")
        with mock.patch.object(cli, "is_root", return_value=True), \
             mock.patch.object(cli, "driver_loaded", return_value=True), \
             mock.patch.object(cli, "detect_cpu", return_value=info):
            code, _, err = self.run_cli("list")
        self.assertEqual(code, 1)
        self.assertIn("--force", err)

    def test_apply_without_saved_config_fails(self):
        info = mock.Mock(family=25, model=33, cores=8, codename="Vermeer", support="supported",
                         description="Vermeer (family 0x19, model 0x21)")
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.conf"
            with mock.patch.object(cli, "CONFIG_FILE", missing), \
                 mock.patch.object(cli, "is_root", return_value=True), \
                 mock.patch.object(cli, "driver_loaded", return_value=True), \
                 mock.patch.object(cli, "detect_cpu", return_value=info):
                code, _, err = self.run_cli("apply")
        self.assertEqual(code, 1)
        self.assertIn("no saved config", err)

    def test_reset_removes_saved_config(self):
        info = mock.Mock(family=25, model=33, cores=8, codename="Vermeer", support="supported",
                         description="Vermeer (family 0x19, model 0x21)")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ryzen-undervolt.conf"
            cli.save(-30, 8, path)
            with mock.patch.object(cli, "CONFIG_FILE", path), \
                 mock.patch("config.CONFIG_FILE", path), \
                 mock.patch.object(cli, "is_root", return_value=True), \
                 mock.patch.object(cli, "driver_loaded", return_value=True), \
                 mock.patch.object(cli, "detect_cpu", return_value=info), \
                 mock.patch.object(cli, "reset_all_offsets") as reset:
                code, out, _ = self.run_cli("reset")
            self.assertEqual(code, 0)
            reset.assert_called_once_with()
            self.assertFalse(path.exists())
            self.assertIn("Removed saved config", out)


if __name__ == "__main__":
    unittest.main()
