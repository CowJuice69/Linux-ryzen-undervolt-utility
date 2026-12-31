#!/bin/bash
set -euo pipefail

INSTALL_DIR="/opt/ryzen-undervolt"
BIN_PATH="/usr/local/bin/ryzen-undervolt"
SERVICE_PATH="/etc/systemd/system/ryzen-undervolt.service"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$EUID" -ne 0 ]; then
    echo "Error: run as root (sudo ./install.sh)" >&2
    exit 1
fi

if [ "${1:-}" = "--uninstall" ]; then
    systemctl disable --now ryzen-undervolt.service 2>/dev/null || true
    rm -f "$SERVICE_PATH" "$BIN_PATH"
    rm -rf "$INSTALL_DIR"
    systemctl daemon-reload 2>/dev/null || true
    echo "Uninstalled ryzen-undervolt."
    exit 0
fi

PYTHON="${PYTHON:-$(command -v python3 || true)}"
if [ -z "$PYTHON" ]; then
    echo "Error: python3 not found" >&2
    exit 1
fi
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
    echo "Error: Python 3.8+ is required (found: $("$PYTHON" --version 2>&1))" >&2
    exit 1
fi

if [ ! -f "/sys/kernel/ryzen_smu_drv/version" ]; then
    echo "Warning: ryzen_smu driver not loaded" >&2
    echo "Install it first: https://github.com/amkillam/ryzen_smu (active fork of leogx9r/ryzen_smu)" >&2
    exit 1
fi

echo "Installing to $INSTALL_DIR..."
install -d -m 0755 "$INSTALL_DIR"
install -m 0644 "$SCRIPT_DIR/ruv.py" "$SCRIPT_DIR/config.py" "$SCRIPT_DIR/cpu.py" "$SCRIPT_DIR/update.py" "$INSTALL_DIR/"
install -m 0755 "$SCRIPT_DIR/cli.py" "$INSTALL_DIR/cli.py"

# Wrapper instead of a symlink: guarantees /opt/ryzen-undervolt is on sys.path
# even on Python < 3.11, where symlinked scripts do not get their real dir added.
cat > "$BIN_PATH" << WRAPPER
#!/bin/sh
exec "$PYTHON" "$INSTALL_DIR/cli.py" "\$@"
WRAPPER
chmod 0755 "$BIN_PATH"

# Systemd service: apply saved config on boot and after resume from sleep/hibernate.
# No RemainAfterExit: a unit that stays "active" is not started again on resume.
cat > "$SERVICE_PATH" << UNIT
[Unit]
Description=Ryzen PBO curve offset
After=multi-user.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target

[Service]
Type=oneshot
ExecStartPre=-/sbin/modprobe ryzen_smu
ExecStart=$PYTHON $INSTALL_DIR/cli.py apply

[Install]
WantedBy=multi-user.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target
UNIT

systemctl daemon-reload
# Units installed by older versions stay "active" until stopped (this does not change offsets).
systemctl stop ryzen-undervolt.service 2>/dev/null || true
systemctl enable ryzen-undervolt.service

echo ""
echo "Done. Commands:"
echo "  sudo ryzen-undervolt set -30       # set, apply and save"
echo "  sudo ryzen-undervolt apply         # apply saved"
echo "  sudo ryzen-undervolt list          # read from SMU"
echo "  sudo ryzen-undervolt reset         # reset to 0 and forget saved config"
echo "  sudo ryzen-undervolt show          # show saved config"
echo "  ryzen-undervolt check-update       # check GitHub for a newer version (no sudo)"
echo "  sudo ./install.sh --uninstall      # remove the utility"
