#!/usr/bin/env bash
#
# build.sh — Build DMT_FILE_REMOVE into a standalone executable with PyInstaller (Linux/Unix).
#
# Produces a single-file binary at: dist/DMT_FILE_REMOVE
# The binary detects sys.frozen and keeps its config + logs next to itself,
# so deploy the binary into its own directory (see install_service.sh).
#
# Usage:
#   ./build.sh            # build using a throwaway virtualenv (.build-venv)
#   ./build.sh --clean    # remove build artifacts (build/ dist/ *.spec) and exit
#
set -euo pipefail

# Always operate from the directory this script lives in.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="DMT_FILE_REMOVE"
ENTRY="DMT_FILE_REMOVE.py"
VENV_DIR=".build-venv"

clean() {
    echo "==> Cleaning build artifacts"
    rm -rf build dist "${APP_NAME}.spec"
}

if [[ "${1:-}" == "--clean" ]]; then
    clean
    echo "==> Done."
    exit 0
fi

# Pick a python interpreter.
PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "ERROR: '$PYTHON' not found. Install Python 3.8+ or set PYTHON=/path/to/python3." >&2
    exit 1
fi

echo "==> Using interpreter: $($PYTHON --version 2>&1) ($PYTHON)"

# Create an isolated build virtualenv so PyInstaller never pollutes system site-packages.
if [[ ! -d "$VENV_DIR" ]]; then
    echo "==> Creating build virtualenv at $VENV_DIR"
    "$PYTHON" -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "==> Installing build dependencies"
pip install --upgrade pip >/dev/null
pip install pyinstaller >/dev/null
if [[ -f requirements.txt ]]; then
    pip install -r requirements.txt >/dev/null
fi

echo "==> Cleaning previous build output"
clean

echo "==> Running PyInstaller"
pyinstaller \
    --onefile \
    --clean \
    --noconfirm \
    --name "$APP_NAME" \
    "$ENTRY"

deactivate

BIN="dist/${APP_NAME}"
if [[ -f "$BIN" ]]; then
    chmod +x "$BIN"
    echo ""
    echo "==> Build complete: $SCRIPT_DIR/$BIN"
    echo "    Install it as a service with: sudo ./install_service.sh"
else
    echo "ERROR: Build finished but $BIN was not produced." >&2
    exit 1
fi
