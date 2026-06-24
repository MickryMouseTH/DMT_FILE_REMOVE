#!/usr/bin/env bash
#
# uninstall_service.sh — Stop and remove the DMT_FILE_REMOVE systemd service.
#
# Removes the unit file and the installed binary. By default it KEEPS the config
# and logs in the install dir; pass --purge to delete the whole install dir too.
#
# Run as root:  sudo ./uninstall_service.sh [--purge]
#
# Environment overrides:
#   SERVICE_NAME (default: dmt-file-remove)
#   INSTALL_DIR  (default: /opt/dmt-file-remove)
#
set -euo pipefail

SERVICE_NAME="${SERVICE_NAME:-dmt-file-remove}"
INSTALL_DIR="${INSTALL_DIR:-/home/dmt-file-remove}"
APP_NAME="DMT_FILE_REMOVE"
UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
PURGE=0

if [[ "${1:-}" == "--purge" ]]; then
    PURGE=1
fi

if [[ $EUID -ne 0 ]]; then
    echo "ERROR: must be run as root. Try: sudo $0" >&2
    exit 1
fi

if ! command -v systemctl >/dev/null 2>&1; then
    echo "ERROR: systemctl not found — this host does not use systemd." >&2
    exit 1
fi

echo "==> Stopping and disabling $SERVICE_NAME"
systemctl stop "$SERVICE_NAME" 2>/dev/null || true
systemctl disable "$SERVICE_NAME" 2>/dev/null || true

if [[ -f "$UNIT_PATH" ]]; then
    echo "==> Removing unit file $UNIT_PATH"
    rm -f "$UNIT_PATH"
fi

echo "==> Reloading systemd"
systemctl daemon-reload
systemctl reset-failed "$SERVICE_NAME" 2>/dev/null || true

if [[ $PURGE -eq 1 ]]; then
    echo "==> Purging install directory $INSTALL_DIR (config + logs included)"
    rm -rf "$INSTALL_DIR"
else
    echo "==> Removing installed binary only (config + logs kept in $INSTALL_DIR)"
    rm -f "$INSTALL_DIR/$APP_NAME"
fi

echo ""
echo "==> Uninstalled: $SERVICE_NAME"
if [[ $PURGE -eq 0 ]]; then
    echo "    Config/logs left in $INSTALL_DIR — run with --purge to remove them too."
fi
