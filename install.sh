#!/usr/bin/env bash
# Install op-env: symlink bin/op-env into PATH and optionally install the Python package.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BIN_SRC="$SCRIPT_DIR/bin/op-env"

# --- Determine install target ---

if [ -d "$HOME/.local/bin" ]; then
  BIN_DIR="$HOME/.local/bin"
elif [ -d "$HOME/bin" ]; then
  BIN_DIR="$HOME/bin"
elif [ -d "/usr/local/bin" ] && [ -w "/usr/local/bin" ]; then
  BIN_DIR="/usr/local/bin"
else
  BIN_DIR="$HOME/.local/bin"
  mkdir -p "$BIN_DIR"
  echo "Created $BIN_DIR — make sure it's in your PATH."
fi

BIN_DEST="$BIN_DIR/op-env"

# --- Symlink ---

if [ -L "$BIN_DEST" ] || [ -e "$BIN_DEST" ]; then
  echo "Replacing existing $BIN_DEST"
  rm "$BIN_DEST"
fi

ln -s "$BIN_SRC" "$BIN_DEST"
echo "Linked: $BIN_DEST → $BIN_SRC"

# --- Python SDK (optional) ---

echo ""
read -rp "Install Python SDK? (requires pip) [y/N] " install_python
if [[ "$install_python" =~ ^[Yy]$ ]]; then
  if command -v pip3 &>/dev/null; then
    pip3 install -e "$SCRIPT_DIR"
  elif command -v pip &>/dev/null; then
    pip install -e "$SCRIPT_DIR"
  else
    echo "ERROR: pip not found" >&2
    exit 1
  fi
  echo "Python SDK installed: from op_env import resolve, load"
  echo "For 1Password SDK support: pip install op-env[sdk]"
fi

# --- Verify ---

echo ""
if command -v op-env &>/dev/null; then
  echo "Done! Run 'op-env help' to get started."
else
  echo "Done! But $BIN_DIR may not be in your PATH."
  echo "Add this to your shell profile:"
  echo "  export PATH=\"$BIN_DIR:\$PATH\""
fi
