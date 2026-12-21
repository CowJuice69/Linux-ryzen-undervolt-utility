# ryzen-undervolt

PBO curve offset for Ryzen 5000 desktop via `ryzen_smu` driver — for boards without curve optimizer in BIOS (B450, X470).

## Compatibility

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

## Requirements

- Linux with `ryzen_smu` kernel module: https://github.com/amkillam/ryzen_smu
- Python 3.8+
- Root privileges

## Install

```bash
sudo ./install.sh
```

Installs to `/opt/ryzen-undervolt`, creates `/usr/local/bin/ryzen-undervolt`, and enables a systemd service that applies your saved config on boot and after resume from sleep/hibernate.

Uninstall:

```bash
sudo ./install.sh --uninstall
```

## Usage

```bash
# Set, apply and save an offset (cores are auto-detected: physical cores, not threads)
sudo ryzen-undervolt set -30

# Override the detected core count
sudo ryzen-undervolt set -30 -c 6

# Apply saved config manually (used by the systemd service)
sudo ryzen-undervolt apply

# Read current offsets from SMU
sudo ryzen-undervolt list

# Show saved config
sudo ryzen-undervolt show

# Reset all offsets to 0 and remove the saved config
sudo ryzen-undervolt reset
```

`reset` also deletes the saved config so the systemd service does not re-apply the undervolt on the next boot.

If the CPU is not a confirmed Vermeer part, or the offset is below `-100 mV`, the command requires `--force` (interactive prompts are not used when stdin is not a terminal). `--force` on `set` skips both checks.

## Recommended offsets

Start conservative and test stability with a stress tool (e.g. `stress-ng`).

| CPU | Safe start | Typical max |
|---|---|---|
| Ryzen 5000 desktop | -20 mV | -50 mV |

Some CPUs clamp the readback value in hardware (a 5800X3D may report `-30 mV` even when asked for `-50 mV`). The CLI shows the requested and read-back value per core and exits with status 1 if any core does not match.

## Config file

Saved to `~/.config/ryzen-undervolt.conf`. When run through `sudo`, `~` is root's home, i.e. `/root/.config/ryzen-undervolt.conf`.

```
offset=-30
cores=8
```

## Tests

```bash
python3 -m unittest discover -v
```

## Support

If this tool is useful to you, you can support development on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/cowjuice69)

## Credits

Based on [svenlange2/Ryzen-5800x3d-linux-undervolting](https://github.com/svenlange2/Ryzen-5800x3d-linux-undervolting).

Driver: [amkillam/ryzen_smu](https://github.com/amkillam/ryzen_smu) (active fork of the now-unmaintained [leogx9r/ryzen_smu](https://github.com/leogx9r/ryzen_smu))
