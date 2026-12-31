# Changelog

All notable changes to ryzen-undervolt for Linux are documented here.

## [1.3.0] - 2026-12-31

### Added

- **Explicit `check-update` command (never a download or install).** `ryzen-undervolt check-update` checks GitHub Releases and prints the newer version with its release-page link. It needs no root, driver or SMU access, and is never called by other commands or the systemd service; no other command uses the network.
- **Safe request and selection.** One bounded HTTPS GitHub request (5 second timeout, 512 KiB cap, no redirects, generic User-Agent, no user or machine data). Drafts and unparsable tags are ignored; the highest strict semantic version wins (pre-releases labelled "pre-release"), only the validated tag is shown and linked, and failures are explained with a non-zero exit code.
- **Installer and tests.** `install.sh` now copies `update.py` and the release workflow byte-compiles it; 19 new offline tests use local JSON fixtures.

### Notes

- Existing versions up to 1.2.0 have no `check-update` and must be updated by hand once with `git pull` and `sudo ./install.sh`.
