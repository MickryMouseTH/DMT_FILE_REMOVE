#!/usr/bin/env bash
#
# install_service.sh — Install the PyInstaller-built DMT_FILE_REMOVE binary as a
# systemd service on Linux.
#
# What it does:
#   1. Copies the pre-built DMT_FILE_REMOVE binary into an install dir
#      (default /home/dmt-file-remove) so the binary's config + logs live beside it
#      (the program keys off sys.frozen). The binary is looked up beside this script
#      first, then in ./dist/.
#   2. Writes a systemd unit at /etc/systemd/system/<service>.service
#   3. Enables it (start on boot) and starts it now.
#
# Run as root:  sudo ./install_service.sh
#
# Environment overrides:
#   SERVICE_NAME (default: dmt-file-remove)
#   INSTALL_DIR  (default: /opt/dmt-file-remove)
#   RUN_AS       (default: root)   user the service runs as
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SERVICE_NAME="${SERVICE_NAME:-dmt-file-remove}"
INSTALL_DIR="${INSTALL_DIR:-/home/dmt-file-remove}"
RUN_AS="${RUN_AS:-root}"
APP_NAME="DMT_FILE_REMOVE"
UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"

# Locate the pre-built binary: prefer one placed next to this script, fall back
# to the PyInstaller default output dir (./dist/).
SRC_BIN=""
for candidate in "$SCRIPT_DIR/$APP_NAME" "$SCRIPT_DIR/dist/$APP_NAME"; do
    if [[ -f "$candidate" ]]; then
        SRC_BIN="$candidate"
        break
    fi
done

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: must be run as root. Try: sudo $0" >&2
    exit 1
fi

if ! command -v systemctl >/dev/null 2>&1; then
    echo "ERROR: systemctl not found — this host does not use systemd." >&2
    exit 1
fi

if [[ -z "$SRC_BIN" ]]; then
    echo "ERROR: built binary '$APP_NAME' not found." >&2
    echo "       Place it next to this script ($SCRIPT_DIR/$APP_NAME)" >&2
    echo "       or build it first with: ./build.sh (produces dist/$APP_NAME)" >&2
    exit 1
fi

echo "==> Using binary: $SRC_BIN"

echo "==> Installing binary to $INSTALL_DIR"
install -d -m 0755 "$INSTALL_DIR"
install -m 0755 "$SRC_BIN" "$INSTALL_DIR/$APP_NAME"

# Preserve an existing config if the service is being re-installed/upgraded.
if [[ -f "$SCRIPT_DIR/${APP_NAME%_*}_config.json" && ! -f "$INSTALL_DIR/File_Remove_config.json" ]]; then
    cp -n "$SCRIPT_DIR/File_Remove_config.json" "$INSTALL_DIR/" 2>/dev/null || true
fi

echo "==> Writing systemd unit to $UNIT_PATH"
cat > "$UNIT_PATH" <<EOF
[Unit]
Description=DMT File Remove — scheduled file cleanup service
After=network.target

[Service]
Type=simple
User=$RUN_AS
WorkingDirectory=$INSTALL_DIR
ExecStart=$INSTALL_DIR/$APP_NAME
Restart=on-failure
RestartSec=10
# The program handles Ctrl+C (SIGINT -> KeyboardInterrupt) for a graceful
# shutdown, so ask systemd to stop it with SIGINT instead of the default SIGTERM.
KillSignal=SIGINT
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
EOF

echo "==> Reloading systemd and enabling service"
systemctl daemon-reload
systemctl enable "$SERVICE_NAME"
systemctl restart "$SERVICE_NAME"

echo ""
echo "==> Installed and started: $SERVICE_NAME"
echo "    Config:  $INSTALL_DIR/File_Remove_config.json"
echo "    Logs:    $INSTALL_DIR/logs/  (and: journalctl -u $SERVICE_NAME -f)"
echo "    Status:  systemctl status $SERVICE_NAME"
echo "    Edit the config above, then: sudo systemctl restart $SERVICE_NAME"
