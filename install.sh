#!/bin/bash
set -e

INSTALL_DIR="/opt/ryzen-undervolt"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$EUID" -ne 0 ]; then
    echo "Error: run as root (sudo ./install.sh)"
    exit 1
fi

if [ ! -f "/sys/kernel/ryzen_smu_drv/version" ]; then
    echo "Warning: ryzen_smu driver not loaded"
    echo "Install it first: https://github.com/amkillam/ryzen_smu (active fork of leogx9r/ryzen_smu)"
    exit 1
fi

echo "Installing to $INSTALL_DIR..."
mkdir -p "$INSTALL_DIR"
cp "$SCRIPT_DIR/ruv.py" "$SCRIPT_DIR/config.py" "$SCRIPT_DIR/cli.py" "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/cli.py"
ln -sf "$INSTALL_DIR/cli.py" /usr/local/bin/ryzen-undervolt

# Systemd service (boot + resume)
cat > /etc/systemd/system/ryzen-undervolt.service << 'UNIT'
[Unit]
Description=Ryzen PBO curve offset
After=multi-user.target

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /opt/ryzen-undervolt/cli.py apply
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target suspend.target hibernate.target
UNIT

systemctl daemon-reload
systemctl enable ryzen-undervolt.service

echo ""
echo "Done. Commands:"
echo "  sudo ryzen-undervolt set -30       # set and save"
echo "  sudo ryzen-undervolt apply         # apply saved"
echo "  sudo ryzen-undervolt list          # read from SMU"
echo "  sudo ryzen-undervolt reset         # reset to 0"
echo "  sudo ryzen-undervolt show          # show saved config"
