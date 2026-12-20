#!/usr/bin/env bash
# Set up a development checkout: uv environment, sample data, AEL and the agent tooling.
# Usage: ./scripts/install.sh
set -euo pipefail

AEL_VERSION="v0.3.0"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
cd "$(dirname "$0")/.."

step() { printf '\n==> %s\n' "$1"; }

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

install_ael() {
  local target expected asset tmp
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64)  target="aarch64-apple-darwin";      expected="28706e5ec4373fa09a58b8ffcd8683aee5a4ae2543779331ee842958372fa016" ;;
    Darwin-x86_64) target="x86_64-apple-darwin";       expected="0ecb43e3bdb0d7b90b42e49e941dd3ab46d9cfb72e8fce1822fe172a442202cd" ;;
    Linux-x86_64)  target="x86_64-unknown-linux-gnu";  expected="77fb50379f891f3ae3923cd16dbd9d64b5da8dfcbc3b19fc58583ac9240c4b4c" ;;
    Linux-aarch64) target="aarch64-unknown-linux-gnu"; expected="09456de5f2de2560cd496b8509034458077e1db5ab458e19edc652a643d38ecb" ;;
    *) echo "No AEL build for $(uname -s)-$(uname -m). Install it from https://ael.sh and run this script again." >&2; return 1 ;;
  esac
  asset="ael-$target.tar.gz"
  tmp="$(mktemp -d)"
  curl -fsSL -o "$tmp/$asset" "https://github.com/0xff-ai/ael/releases/download/$AEL_VERSION/$asset"
  if [ "$(sha256_of "$tmp/$asset")" != "$expected" ]; then
    echo "Checksum mismatch for $asset; not installed." >&2
    rm -rf "$tmp"
    return 1
  fi
  mkdir -p "$BIN_DIR"
  tar -xzf "$tmp/$asset" -C "$BIN_DIR" ael
  chmod +x "$BIN_DIR/ael"
  rm -rf "$tmp"
  export PATH="$BIN_DIR:$PATH"
  echo "Installed ael $AEL_VERSION to $BIN_DIR (add it to your PATH if it is not there)."
}

step "uv"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv --version

step "Python environment"
uv sync

step "Sample data"
uv run python scripts/fetch_samples.py

step "AEL"
if ! command -v ael >/dev/null 2>&1; then
  install_ael
fi
ael --version

step "Agent skills and hooks"
ael skill install --all
ael hook install claude-code
ael hook install git-pre-commit

step "Check"
uv run pytest -q
ael check --strict

printf '\nDevelopment setup complete.\n'
