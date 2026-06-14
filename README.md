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

## Requirements

- Linux with `ryzen_smu` kernel module: https://github.com/amkillam/ryzen_smu
- Python 3.8+
- Root privileges

## Install

```bash
sudo ./install.sh
```

Installs to `/opt/ryzen-undervolt`, creates `/usr/local/bin/ryzen-undervolt`, and enables a systemd service that applies your saved config on boot and resume from sleep.

## Usage

```bash
# Set offset and save
sudo ryzen-undervolt set -30

# Set with custom core count
sudo ryzen-undervolt set -30 -c 8

# Apply saved config manually
sudo ryzen-undervolt apply

# Read current offsets from SMU
sudo ryzen-undervolt list

# Show saved config
sudo ryzen-undervolt show

# Reset all offsets to 0
sudo ryzen-undervolt reset
```

## Recommended offsets

Start conservative and test stability with a stress tool (e.g. `stress-ng`).

| CPU | Safe start | Typical max |
|---|---|---|
| Ryzen 5000 desktop | -20 mV | -50 mV |

Use `--force` to skip the warning for values below -100 mV.

## Config file

Saved to `~/.config/ryzen-undervolt.conf`:
```
offset=-30
cores=8
```

## Credits

Based on [svenlange2/Ryzen-5800x3d-linux-undervolting](https://github.com/svenlange2/Ryzen-5800x3d-linux-undervolting).

Driver: [amkillam/ryzen_smu](https://github.com/amkillam/ryzen_smu) (active fork of the now-unmaintained [leogx9r/ryzen_smu](https://github.com/leogx9r/ryzen_smu))

## Uninstall

```bash
sudo systemctl disable --now ryzen-undervolt.service
sudo rm -rf /opt/ryzen-undervolt /usr/local/bin/ryzen-undervolt /etc/systemd/system/ryzen-undervolt.service
```
