#!/bin/bash
# Chạy trong terminal Codespaces. Mở cổng 8080 thành Public.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -x "$HOME/lc0/build/release/lc0" ]]; then
  export LC0_BIN="$HOME/lc0/build/release/lc0"
elif command -v lc0 >/dev/null 2>&1; then
  export LC0_BIN="$(command -v lc0)"
else
  sudo apt-get update
  sudo apt-get install -y lc0
  export LC0_BIN="$(command -v lc0)"
fi
export LC0_WEIGHTS="$PWD/weights/t1-256x10-distilled-swa-2432500.pb.gz"
if [[ ! -f "$LC0_WEIGHTS" ]]; then
  echo "Thiếu file trọng số: $LC0_WEIGHTS" >&2
  exit 1
fi
if [[ -n "${CODESPACE_NAME:-}" ]]; then
  echo "URL điện thoại: https://${CODESPACE_NAME}-8080.app.github.dev"
fi
exec python3 -m server.app
