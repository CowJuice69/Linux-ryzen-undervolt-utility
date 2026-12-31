# Changelog

All notable changes to ryzen-undervolt for Linux are documented here.

## [Unreleased]

### Added

- **Explicit `check-update` command.** `ryzen-undervolt check-update` checks GitHub Releases for a newer version and prints it with its release page link. It never downloads or installs anything and never changes config, offsets or the systemd service.
- **No root, no hardware, never in the boot path.** The command skips the root, driver and CPU checks, never touches the SMU, and is never called by `set`, `apply`, `list`, `reset`, `show` or the systemd unit. No other command uses the network.
- **Safe, minimal request.** Standard-library `urllib` only: one HTTPS GET to the fixed GitHub releases endpoint with a 5 second timeout, a 512 KiB response cap, no redirects, the generic User-Agent `ryzen-undervolt-update-check` and no user or machine data.
- **Correct version selection.** Drafts and unparsable tags are skipped; releases and pre-releases are compared as semantic versions with numeric ordering (`1.10.0` > `1.9.0`, `1.2.0` > `1.2.0-beta.1`) and the highest is chosen, not the first item. Pre-releases are labelled `(pre-release)`. Only the strictly validated version tag is shown, and the link is built from the fixed release-page URL plus that tag; response URLs and other text are ignored. Failures are explained with a non-zero exit code.
- **Installer and release workflow.** `install.sh` now copies `update.py` to `/opt/ryzen-undervolt`, and the release workflow byte-compiles it.
- **Tests.** 19 new offline tests (63 total) use local JSON fixtures and cover numeric/pre-release ordering, strict tag parsing, drafts/invalid tags, highest-version selection, size limits, error handling, the CLI command and that other commands never touch the network.

### Notes

- Existing versions (1.2.0 and older) do not have `check-update` and must be updated by hand once: `git pull`, then `sudo ./install.sh` again. Update notices remain informational only; updating is still manual.
