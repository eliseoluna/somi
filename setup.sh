#!/usr/bin/env bash

set -Eeuo pipefail

#-----------------------------------------------------------------------
# Somi setup script
#-----------------------------------------------------------------------

# Always work from the directory containing this script
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo
echo "================================================================"
echo "                      Somi setup script"
echo "================================================================"
echo


# -----------------------------------------------------------------------
# 1. Install basic system dependencies
# -----------------------------------------------------------------------

echo "-> Checking system dependencies..."

if command -v dnf >/dev/null 2>&1; then
    echo "Fedora detected."

    sudo dnf install -y \
        git \
        curl \
        portaudio \
        libnotify
else
    echo
    echo "WARNING"
    echo "Automatic system dependency installation currently"
    echo "supports Fedora only."
    echo
    echo "Make sure Git, curl, and PortAudio are installed."
    echo
fi


# -----------------------------------------------------------------------
# 2. Install uv
# -----------------------------------------------------------------------

echo
echo "-> Checking for uv..."

if ! command -v uv >/dev/null 2>&1; then
    echo "uv not found. Installing uv..."

    curl -LsSf https://astral.sh/uv/install.sh | sh

    # uv normally installs here.
    export PATH="$HOME/.local/bin:$PATH"
    hash -r
fi

if ! command -v uv >/dev/null 2>&1; then
    echo
    echo "ERROR: uv installation failed."
    echo
    echo "Restart your terminal and try again."
    exit 1
fi

echo "✓ $(uv --version)"


# -----------------------------------------------------------------------
# 3. Create/sync Python environment
# -----------------------------------------------------------------------

echo
echo "-> Setting up SOMI Python environment..."

uv sync --locked
uv run --no-sync python setup_models.py

echo "Setup complete. Review the configuration path printed above."
echo "The local server default is http://127.0.0.1:8080/v1."
echo "Set your provider and model before running uv run somi."

if command -v notify-send >/dev/null 2>&1 && [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
    notify-send "Somi setup complete" "Review your configuration, then run uv run somi." || true
fi
