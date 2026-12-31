import io
import json
import socket
import sys
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import cli
import update

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class VersionTests(unittest.TestCase):
    def test_numeric_comparison(self):
        self.assertGreater(update.parse_version("v1.10.0"), update.parse_version("v1.9.0"))
        self.assertGreater(update.parse_version("v1.2.10"), update.parse_version("v1.2.9"))
        self.assertGreater(update.parse_version("v2.0.0"), update.parse_version("v1.99.99"))

    def test_release_is_newer_than_prerelease(self):
        self.assertGreater(update.parse_version("v1.2.0"), update.parse_version("v1.2.0-beta.1"))
        self.assertGreater(update.parse_version("v1.2.0-rc.1"), update.parse_version("v1.2.0-beta.11"))
        self.assertGreater(update.parse_version("v1.2.0-beta.11"), update.parse_version("v1.2.0-beta.2"))
        self.assertGreater(update.parse_version("v1.2.0-beta.2"), update.parse_version("v1.2.0-beta"))
        self.assertGreater(update.parse_version("v1.2.0-beta"), update.parse_version("v1.2.0-alpha.1"))
        self.assertGreater(update.parse_version("v1.2.0-alpha.1"), update.parse_version("v1.2.0-alpha"))
        self.assertGreater(update.parse_version("v1.2.0-alpha"), update.parse_version("v1.2.0-1"))

    def test_build_metadata_is_ignored(self):
        self.assertEqual(update.parse_version("v1.2.3+build.5"), update.parse_version("v1.2.3"))
        self.assertFalse(update.parse_version("v1.2.3+build.5").is_prerelease)

    def test_invalid_tags_are_rejected(self):
        for tag in (
            "", "1.2", "v1", "v1.2.3.4", "v01.2.3", "v1.02.3", "v1.2.03", "V1.2.3",
            "v1.2.3-", "v1.2.3-beta..1", "v1.2.3-beta.01", "v1.2.3+", "v1.2.3+bad!",
            "v1.2.3 ", " v1.2.3", "v1.2.3\n", "v1.2.3/../../x", "v1.2.3?x=1",
            "release-1.2.3", 123, None,
            "v" + "9" * 200 + ".0.0",
        ):
            with self.subTest(tag=tag):
                self.assertIsNone(update.parse_version(tag))


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = (FIXTURES / "releases.json").read_bytes()
        self.current = update.parse_version("1.1.0")

    def test_selects_highest_version_not_first_item(self):
        latest = update.parse_latest(self.fixture, self.current)
        self.assertIsNotNone(latest)
        self.assertEqual(latest.version, update.parse_version("1.10.0"))
        self.assertEqual(latest.tag, "v1.10.0")
        self.assertFalse(latest.prerelease)
        self.assertEqual(
            latest.url,
            "https://github.com/CowJuice69/Linux-ryzen-undervolt-utility/releases/tag/v1.10.0",
        )

    def test_draft_invalid_and_remote_urls_are_ignored(self):
        data = json.loads(self.fixture)
        self.assertIn("http://127.0.0.1/should-never-be-used", json.dumps(data))
        latest = update.parse_latest(self.fixture, self.current)
        self.assertNotIn("127.0.0.1", latest.url)
        self.assertNotIn("javascript", latest.url)
        self.assertNotIn("rm -rf", latest.url)
        self.assertNotEqual(latest.tag, "v9.0.0")

    def test_prerelease_is_included_and_labelled(self):
        data = [
            {"tag_name": "v1.3.0", "draft": False, "prerelease": False},
            {"tag_name": "v1.4.0-beta.1", "draft": False, "prerelease": True},
            {"tag_name": "v1.3.9", "draft": True, "prerelease": False},
        ]
        latest = update.select_latest(data, update.parse_version("1.2.0"))
        self.assertEqual(latest.label, "v1.4.0-beta.1 (pre-release)")
        self.assertTrue(latest.prerelease)
        self.assertTrue(latest.url.endswith("/releases/tag/v1.4.0-beta.1"))

    def test_github_prerelease_flag_labels_release_tag(self):
        data = [{"tag_name": "v2.0.0", "draft": False, "prerelease": True}]
        latest = update.select_latest(data, self.current)
        self.assertEqual(latest.label, "v2.0.0 (pre-release)")

    def test_same_version_prerelease_is_not_newer(self):
        data = [{"tag_name": "v1.2.0-beta.1", "draft": False, "prerelease": True}]
        self.assertIsNone(update.select_latest(data, update.parse_version("1.2.0")))

    def test_up_to_date_or_no_valid_release(self):
        self.assertIsNone(update.select_latest(
            [{"tag_name": "v1.2.0", "draft": False, "prerelease": False}],
            update.parse_version("1.2.0"),
        ))
        self.assertIsNone(update.select_latest([], self.current))
        self.assertIsNone(update.select_latest(
            [{"tag_name": "nope", "draft": False}, {"tag_name": "v9.0.0", "draft": True}],
            self.current,
        ))

    def test_invalid_payloads_raise_explained_errors(self):
        for body, fragment in (
            (b"not json", "invalid JSON"),
            (b"{}", "unexpected"),
            (b'"text"', "unexpected"),
            (b"\xff", "invalid JSON"),
            (b"[" + b" " * update.MAX_RESPONSE_BYTES + b"]", "larger than"),
        ):
            with self.subTest(fragment=fragment):
                with self.assertRaises(update.UpdateCheckError) as ctx:
                    update.parse_latest(body, self.current)
                self.assertIn(fragment, str(ctx.exception))


class OfflineCheckTests(unittest.TestCase):
    def setUp(self):
        self.fixture = (FIXTURES / "releases.json").read_bytes()

    def test_check_uses_injected_fixture_not_network(self):
        with mock.patch.object(update, "_https_get", side_effect=AssertionError("network used")):
            latest = update.check_for_update("1.1.0", fetch=lambda: self.fixture)
        self.assertEqual(latest.tag, "v1.10.0")

    def test_network_failure_is_propagated_for_manual_explanation(self):
        def fail():
            raise update.UpdateCheckError("the request timed out after 5 seconds")

        with self.assertRaises(update.UpdateCheckError) as ctx:
            update.check_for_update("1.1.0", fetch=fail)
        self.assertIn("timed out", str(ctx.exception))

    def test_non_https_url_is_refused(self):
        with self.assertRaises(update.UpdateCheckError):
            update._https_get("http://example.invalid/releases")

    def test_https_get_maps_timeout_and_http_errors_without_network(self):
        with mock.patch.object(update.urllib.request, "build_opener") as build_opener:
            build_opener.return_value.open.side_effect = urllib.error.URLError(
                socket.timeout("timed out")
            )
            with self.assertRaises(update.UpdateCheckError) as ctx:
                update._https_get(update.RELEASES_API_URL)
        self.assertIn("timed out after 5 seconds", str(ctx.exception))

        http_error = urllib.error.HTTPError(update.RELEASES_API_URL, 403, "Forbidden", {}, None)
        with mock.patch.object(update.urllib.request, "build_opener") as build_opener:
            build_opener.return_value.open.side_effect = http_error
            with self.assertRaises(update.UpdateCheckError) as ctx:
                update._https_get(update.RELEASES_API_URL)
        self.assertIn("GitHub returned HTTP 403", str(ctx.exception))


class CheckUpdateCommandTests(unittest.TestCase):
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

    def test_check_update_reports_newer_release_without_root_or_driver(self):
        latest = update.LatestRelease(update.parse_version("v1.4.0-beta.1"), "v1.4.0-beta.1", True)
        with mock.patch.object(cli.update, "check_for_update", return_value=latest), \
             mock.patch.object(cli.update, "_https_get", side_effect=AssertionError("network used")), \
             mock.patch.object(cli, "is_root", side_effect=AssertionError("root checked")), \
             mock.patch.object(cli, "driver_loaded", side_effect=AssertionError("driver checked")), \
             mock.patch.object(cli, "detect_cpu", side_effect=AssertionError("cpu checked")):
            code, out, _ = self.run_cli("check-update")
        self.assertEqual(code, 0)
        self.assertIn("New version available: v1.4.0-beta.1 (pre-release)", out)
        self.assertIn(
            "Release page: https://github.com/CowJuice69/Linux-ryzen-undervolt-utility/releases/tag/v1.4.0-beta.1",
            out,
        )
        self.assertIn("Nothing was downloaded or installed", out)

    def test_check_update_reports_up_to_date(self):
        with mock.patch.object(cli.update, "check_for_update", return_value=None):
            code, out, _ = self.run_cli("check-update")
        self.assertEqual(code, 0)
        self.assertIn("is up to date", out)

    def test_check_update_failure_is_explained_and_nonzero(self):
        error = update.UpdateCheckError("GitHub returned HTTP 403")
        with mock.patch.object(cli.update, "check_for_update", side_effect=error):
            code, _, err = self.run_cli("check-update")
        self.assertEqual(code, 1)
        self.assertIn("could not check for updates: GitHub returned HTTP 403", err)

    def test_other_commands_never_touch_the_network(self):
        with mock.patch.object(cli.update, "_https_get", side_effect=AssertionError("network used")), \
             mock.patch.object(cli, "CONFIG_FILE", Path("missing-config-for-test.conf")):
            code, out, _ = self.run_cli("show")
        self.assertEqual(code, 0)
        self.assertIn("no config saved yet", out)


if __name__ == "__main__":
    unittest.main()
