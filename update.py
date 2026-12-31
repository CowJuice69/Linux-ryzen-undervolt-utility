"""GitHub release update notice for the explicit `check-update` command.

Standard library only. The only network code is `_https_get()`, called from
`check_for_update()`; nothing in the SMU or systemd `apply` path imports or
calls it. The check only reports a newer version and the release page URL.
"""

import json
import re
import socket
import urllib.error
import urllib.request
from functools import total_ordering

REPOSITORY = "CowJuice69/Linux-ryzen-undervolt-utility"
RELEASES_API_URL = (
    "https://api.github.com/repos/CowJuice69/Linux-ryzen-undervolt-utility/releases?per_page=20"
)
RELEASE_PAGE_BASE = (
    "https://github.com/CowJuice69/Linux-ryzen-undervolt-utility/releases/tag/"
)
USER_AGENT = "ryzen-undervolt-update-check"
TIMEOUT_SECONDS = 5
MAX_RESPONSE_BYTES = 512 * 1024

# Semantic Versioning 2.0.0 with an optional leading "v" (the tag convention).
_SEMVER_RE = re.compile(
    r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?",
    re.ASCII,
)


class UpdateCheckError(Exception):
    """Raised when the manual update check cannot produce an answer."""


@total_ordering
class Version:
    """Strict semantic version; build metadata is ignored for ordering."""

    __slots__ = ("major", "minor", "patch", "prerelease")

    def __init__(self, major, minor, patch, prerelease=()):
        self.major = major
        self.minor = minor
        self.patch = patch
        self.prerelease = tuple(prerelease)

    @property
    def is_prerelease(self):
        return bool(self.prerelease)

    def _compare(self, other):
        own = (self.major, self.minor, self.patch)
        theirs = (other.major, other.minor, other.patch)
        if own != theirs:
            return -1 if own < theirs else 1
        return _compare_prerelease(self.prerelease, other.prerelease)

    def __eq__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return self._compare(other) == 0

    def __lt__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return self._compare(other) < 0

    def __hash__(self):
        return hash((self.major, self.minor, self.patch, self.prerelease))

    def __str__(self):
        text = "{}.{}.{}".format(self.major, self.minor, self.patch)
        if self.prerelease:
            text += "-" + ".".join(self.prerelease)
        return text


def _compare_prerelease(left, right):
    """SemVer 2.0.0 precedence: a release is newer than any pre-release."""
    if not left and not right:
        return 0
    if not left:
        return 1
    if not right:
        return -1
    for l_id, r_id in zip(left, right):
        if l_id == r_id:
            continue
        l_num = l_id.isdigit()
        r_num = r_id.isdigit()
        if l_num and r_num:
            l_value, r_value = int(l_id), int(r_id)
            if l_value != r_value:
                return -1 if l_value < r_value else 1
            continue
        if l_num != r_num:
            return -1 if l_num else 1
        return -1 if l_id < r_id else 1
    if len(left) == len(right):
        return 0
    return -1 if len(left) < len(right) else 1


def parse_version(tag):
    """Return a Version for a strict release tag, or None if it is not valid."""
    if not isinstance(tag, str) or len(tag) > 128:
        return None
    match = _SEMVER_RE.fullmatch(tag)
    if match is None:
        return None
    try:
        major, minor, patch = (int(match.group(index)) for index in (1, 2, 3))
    except ValueError:
        return None
    prerelease = tuple(match.group(4).split(".")) if match.group(4) else ()
    return Version(major, minor, patch, prerelease)


class LatestRelease:
    """A validated newer release. The URL is built only from constants and the
    validated tag; no other text from the response is kept."""

    __slots__ = ("version", "tag", "prerelease")

    def __init__(self, version, tag, prerelease):
        self.version = version
        self.tag = tag
        self.prerelease = bool(prerelease)

    @property
    def url(self):
        return RELEASE_PAGE_BASE + self.tag

    @property
    def label(self):
        return self.tag + (" (pre-release)" if self.prerelease else "")


def _is_better(candidate, current):
    if candidate.version != current.version:
        return candidate.version > current.version
    # Same version: prefer the non-prerelease release when both tags exist.
    return current.prerelease and not candidate.prerelease


def select_latest(releases, current):
    """Pick the highest valid, non-draft release from parsed JSON data."""
    best = None
    for item in releases:
        if not isinstance(item, dict):
            continue
        if item.get("draft") is True:
            continue
        tag = item.get("tag_name")
        version = parse_version(tag)
        if version is None:
            continue
        prerelease = version.is_prerelease or item.get("prerelease") is True
        candidate = LatestRelease(version, tag, prerelease)
        if best is None or _is_better(candidate, best):
            best = candidate
    if best is None or not best.version > current:
        return None
    return best


def parse_latest(body, current):
    """Validate a bounded JSON response and return the newer release, if any."""
    if not isinstance(body, (bytes, bytearray)):
        raise UpdateCheckError("invalid response from GitHub")
    if len(body) > MAX_RESPONSE_BYTES:
        raise UpdateCheckError(
            "response is larger than {} bytes".format(MAX_RESPONSE_BYTES)
        )
    try:
        data = json.loads(bytes(body).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise UpdateCheckError("GitHub returned an invalid JSON response") from None
    if not isinstance(data, list):
        raise UpdateCheckError("GitHub returned an unexpected response")
    return select_latest(data, current)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _https_get(url):
    """Fetch the releases endpoint over HTTPS with a timeout and a size limit."""
    if not url.startswith("https://"):
        raise UpdateCheckError("refusing a non-HTTPS update check")
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
        method="GET",
    )
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            status = getattr(response, "status", None)
            if status is None:
                status = response.getcode()
            if status != 200:
                raise UpdateCheckError("GitHub returned HTTP {}".format(status))
            length = response.headers.get("Content-Length")
            if length is not None:
                try:
                    if int(length) > MAX_RESPONSE_BYTES:
                        raise UpdateCheckError(
                            "response is larger than {} bytes".format(MAX_RESPONSE_BYTES)
                        )
                except ValueError:
                    pass
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise UpdateCheckError(
                    "response is larger than {} bytes".format(MAX_RESPONSE_BYTES)
                )
            return body
    except UpdateCheckError:
        raise
    except urllib.error.HTTPError as exc:
        raise UpdateCheckError("GitHub returned HTTP {}".format(exc.code)) from None
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise UpdateCheckError(
                "the request timed out after {} seconds".format(TIMEOUT_SECONDS)
            ) from None
        raise UpdateCheckError("network error: {}".format(reason)) from None
    except (socket.timeout, TimeoutError):
        raise UpdateCheckError(
            "the request timed out after {} seconds".format(TIMEOUT_SECONDS)
        ) from None
    except OSError as exc:
        raise UpdateCheckError("network error: {}".format(exc)) from None


def check_for_update(current, fetch=None):
    """Return the newer LatestRelease, or None when already up to date.

    `fetch` is an injectable zero-argument callable for local-fixture tests;
    when omitted the single HTTPS GET is made. Any failure raises
    UpdateCheckError so the manual command can explain it.
    """
    current_version = parse_version(current)
    if current_version is None:
        raise UpdateCheckError("cannot parse current version {!r}".format(current))
    body = fetch() if fetch is not None else _https_get(RELEASES_API_URL)
    return parse_latest(body, current_version)
