#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
PORT="${1:-8000}"
HOST="${HOST:-127.0.0.1}"

echo "Home Survey 3D"
echo "Open http://localhost:${PORT}/ in a browser (Ctrl-C to stop)."
exec python3 -m http.server "${PORT}" --bind "${HOST}"
