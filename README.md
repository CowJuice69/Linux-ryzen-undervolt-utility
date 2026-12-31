<div align="center">

# ⚡ ryzen-undervolt (Linux)

### PBO Curve Optimizer undervolting for Ryzen 5000 on Linux — even on boards whose BIOS has no Curve Optimizer (B450, X470).

[![Release](https://img.shields.io/github/v/release/CowJuice69/Linux-ryzen-undervolt-utility?style=for-the-badge&label=release)](https://github.com/CowJuice69/Linux-ryzen-undervolt-utility/releases)
[![Linux](https://img.shields.io/badge/Linux-x86__64-fcc624?style=for-the-badge&logo=linux&logoColor=black)](#requirements)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)](#requirements)
[![License: MIT](https://img.shields.io/badge/license-MIT-3b82f6?style=for-the-badge)](LICENSE)

[**🪟 Windows version**](https://github.com/CowJuice69/ryzen-undervolt-windows) · [**🐛 Report an issue**](https://github.com/CowJuice69/Linux-ryzen-undervolt-utility/issues) · [**☕ Support on Ko-fi**](https://ko-fi.com/cowjuice69)

</div>

---

**ryzen-undervolt** sets a PBO Curve Optimizer offset on Ryzen 5000 desktop CPUs through the [`ryzen_smu`](https://github.com/amkillam/ryzen_smu) kernel driver. It is a small Python CLI plus a systemd service that applies your saved offset on boot and after resume from sleep/hibernate.

Ideal for boards like **B450 and X470** where the BIOS has no Curve Optimizer — you get the undervolt from Linux instead.

## ✨ Why use it

- **Works where the BIOS won't** — no Curve Optimizer in your motherboard? Set it from the OS.
- **Set and forget** — `sudo ryzen-undervolt set -20` applies, saves and the systemd service re-applies it automatically after boot and resume.
- **Auto-detects your CPU** — reads `/proc/cpuinfo` for the codename and physical core count; cores default to your real physical cores, not threads.
- **Reads back from the SMU** — shows requested vs. read-back values per core and exits non-zero if the CPU clamped the offset.
- **Safe by default** — refuses untested CPUs unless `--force` is passed, asks for confirmation (or `--force`) for offsets below `-25 mV`, and validates config atomically with `0600` permissions.
- **Tiny and auditable** — pure Python 3.8+, no third-party packages, 63 unit tests.

> [!WARNING]
> Undervolting can cause crashes or corrupted data on an unstable CPU. Start conservative (see [Recommended offsets](#recommended-offsets)), test with a stress tool, and reset with `sudo ryzen-undervolt reset` if needed. Use at your own risk.

## 🚀 Quick start

1. **Install the `ryzen_smu` kernel driver** and make sure it is loaded:
   ```bash
   # follow the instructions at https://github.com/amkillam/ryzen_smu
   sudo modprobe ryzen_smu
   # this file should now exist:
   ls /sys/kernel/ryzen_smu_drv/version
   ```

2. **Clone the repo and run the installer** (root is required):
   ```bash
   git clone https://github.com/CowJuice69/Linux-ryzen-undervolt-utility.git
   cd Linux-ryzen-undervolt-utility
   sudo ./install.sh
   ```
   This installs to `/opt/ryzen-undervolt`, creates the `ryzen-undervolt` command in `/usr/local/bin`, and enables a systemd service that applies your saved config on boot and after sleep/hibernate.

3. **Read the current offsets, then apply a conservative one:**
   ```bash
   sudo ryzen-undervolt list      # read-only: shows offsets currently in the SMU
   sudo ryzen-undervolt set -20   # apply, save, and let the service restore it automatically
   ```

4. **Verify and test stability.** Run `sudo ryzen-undervolt list` again and check the readback; stress-test with a tool such as `stress-ng`. If unstable, run `sudo ryzen-undervolt reset`: a reboot clears the offsets, but the service applies the saved one again. If the system crashes before you can log in, boot with `systemd.mask=ryzen-undervolt.service` on the kernel command line, then run the reset:
   ```bash
   sudo ryzen-undervolt reset     # sets all offsets to 0 and removes the saved config
   ```

To uninstall completely:

```bash
sudo ./install.sh --uninstall
```

## ⌨️ Commands

All SMU commands are run with `sudo`. The optional `check-update` command is the exception: run it as your normal user (no root needed).

```bash
# Set, apply and save an offset (physical cores are detected automatically)
sudo ryzen-undervolt set -30

# Override the detected core count
sudo ryzen-undervolt set -30 -c 6

# Apply saved config manually (this is what the systemd service runs)
sudo ryzen-undervolt apply

# Read current offsets from the SMU
sudo ryzen-undervolt list

# Show saved config
sudo ryzen-undervolt show

# Reset all offsets to 0 and remove the saved config
sudo ryzen-undervolt reset

# Check GitHub Releases for a newer version (no sudo; only this command uses the network)
ryzen-undervolt check-update
```

`reset` also deletes the saved config, so the systemd service will not re-apply the undervolt on the next boot.

If the CPU is not a confirmed Vermeer part, the command requires `--force`. Offsets below `-25 mV` ask for confirmation, or need `--force` when stdin is not a terminal. The minimum is `-30 mV`, the Zen 3 limit. `--force` on `set` skips both checks.

## 🔔 Update notice

`ryzen-undervolt check-update` is an explicit, optional notice. It only **reports** a newer version and its release page link; it never downloads or installs anything and never changes your config, offsets or service.

- **No root, no hardware access.** It does not call the root/driver/CPU checks, does not touch the SMU and works without `ryzen_smu`. Run it without `sudo`. It is never called by `set`, `apply`, `list`, `reset`, `show` or the systemd service, so nothing in the boot/resume path uses the network.
- **What it sends:** one HTTPS GET to `https://api.github.com/repos/CowJuice69/Linux-ryzen-undervolt-utility/releases?per_page=20` using Python's standard-library `urllib`, with a 5 second timeout, a 512 KiB response cap, no redirects, the generic User-Agent `ryzen-undervolt-update-check` and no user or machine data.
- **What it shows:** drafts and unparsable tags are ignored; all valid releases, including pre-releases, are compared as semantic versions with numeric ordering (so `1.10.0` is newer than `1.9.0`, and `1.2.0` is newer than `1.2.0-beta.1`) and the highest is chosen — never just the first item. Pre-releases are labelled `(pre-release)`. Only the strictly validated version tag is displayed, and the release link is built from the fixed release-page URL plus that tag; no other text or URL from the response is used.
- **Failures are explained:** if the request fails, the command prints the reason (timeout, HTTP status, oversized or invalid response, network error) and exits non-zero.
- **Existing versions must be updated by hand once.** Releases up to 1.2.0 have no `check-update` command and must be updated manually one time: run `git pull`, then `sudo ./install.sh` again (the installer now copies `update.py` too). After that, update notices are still only informational — updating remains a manual `git pull` and `sudo ./install.sh`.

<a id="recommended-offsets"></a>

## 🌡️ Recommended offsets

Start conservative and test stability with a stress tool (for example `stress-ng`).

| CPU | Safe start | Typical max |
|---|---|---|
| Ryzen 5000 desktop | -20 mV | -30 mV |

Configs saved by older versions with an offset below `-30 mV` are rejected; run `set` again. Some CPUs clamp the readback value in hardware. The CLI shows the requested and read-back value per core and exits with status 1 if any core does not match.

## 🧩 Compatibility

| CPU | Codename | Status |
|---|---|---|
| Ryzen 7 5700X3D | Vermeer | ✓ confirmed |
| Ryzen 7 5800X3D | Vermeer | ✓ confirmed |
| Ryzen 5000 desktop (5600X, 5700X, 5800X, 5900X, 5950X) | Vermeer | ⚠ should work, untested |
| Ryzen 5000 APU (5600G, 5700G) | Cezanne | ⚠ untested |
| Ryzen 4000 APU (4600G, 4700G) | Renoir | ✗ different opcodes |
| Ryzen 3000 desktop (3600, 3700X, 3900X) | Matisse | ✗ different opcodes |
| Ryzen 7000 desktop (7600X, 7700X, 7900X) | Raphael | ✗ not supported |
| Ryzen 9000 desktop (9600X, 9700X, 9900X) | Granite Ridge | ✗ not supported |

The CPU is detected from `/proc/cpuinfo`. Only Vermeer (family `0x19`, model `0x21`) runs without confirmation; any other CPU is refused unless `--force` is passed.

<a id="requirements"></a>

## 📋 Requirements

- Linux x86_64
- [`ryzen_smu`](https://github.com/amkillam/ryzen_smu) kernel module loaded
- Python 3.8+
- Root privileges

## ⚙️ Config file

Saved to `~/.config/ryzen-undervolt.conf`. When run through `sudo`, `~` is root's home, i.e. `/root/.config/ryzen-undervolt.conf`.

```
offset=-30
cores=8
```

## 🧪 Tests

```bash
python3 -m unittest discover -v
```

Runs 63 unit tests (no hardware, root or network required; the update notice tests use local fixtures in `tests/fixtures/`).

## ❓ FAQ and troubleshooting

**`install.sh` says the `ryzen_smu` driver is not loaded.** Install the driver from [amkillam/ryzen_smu](https://github.com/amkillam/ryzen_smu), run `sudo modprobe ryzen_smu`, and check that `/sys/kernel/ryzen_smu_drv/version` exists before installing again.

**My CPU is refused.** Only Vermeer (Ryzen 5000 desktop, e.g. 5700X3D/5800X3D) is confirmed. Other CPUs need `--force` and are unsupported/untested — use at your own risk.

**The offset does not match what I asked for.** Some chips clamp the offset in hardware. The CLI reports requested vs. read-back per core and exits with status 1 on mismatch. Try a smaller offset.

**Will the undervolt come back after a reboot or sleep?** Yes — the installer enables a systemd service that runs `apply` on boot and after resume from sleep/hibernate, as long as a saved config exists. Run `set` once after installing to create it.

**How do I upgrade from 1.1.0?** Update the repository (`git pull`) and run `sudo ./install.sh` again. The installer replaces the files in `/opt/ryzen-undervolt` and rewrites the systemd service; 1.1.0 installed a service that stayed active after boot and therefore was not re-run on resume. Your saved config is kept. If you saved an offset below `-30 mV`, run `set` again with a supported value.

**How do I undo everything?** `sudo ryzen-undervolt reset` sets offsets to 0 and removes the saved config; `sudo ./install.sh --uninstall` removes the tool, command and systemd service.

**Can I use UXTU or another tool at the same time?** Avoid running multiple SMU tuning tools together; they can conflict.

## 🙏 Credits

- Based on [svenlange2/Ryzen-5800x3d-linux-undervolting](https://github.com/svenlange2/Ryzen-5800x3d-linux-undervolting)
- Driver: [amkillam/ryzen_smu](https://github.com/amkillam/ryzen_smu) (active fork of the now-unmaintained [leogx9r/ryzen_smu](https://github.com/leogx9r/ryzen_smu))

## 📄 License

MIT — see [LICENSE](LICENSE).

<div align="center">

If this tool is useful to you, you can support development on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/cowjuice69)

</div>

## Credits

Created and maintained by [CowJuice69](https://github.com/CowJuice69). Bug fixes and code review with help from [Claude](https://claude.com) (Anthropic).
