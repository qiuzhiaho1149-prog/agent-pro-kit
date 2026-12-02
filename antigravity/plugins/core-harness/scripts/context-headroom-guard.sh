#!/bin/sh
set -eu

SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
PY_BIN=""
if [ -x /Library/Developer/CommandLineTools/usr/bin/python3 ]; then
    PY_BIN="/Library/Developer/CommandLineTools/usr/bin/python3"
else
    for cand in /usr/bin/python3 "$HOME/.local/bin/python3" "$(command -v python3 2>/dev/null || true)"; do
        if [ -n "$cand" ] && [ -x "$cand" ] && "$cand" --version >/dev/null 2>&1; then
            PY_BIN="$cand"
            break
        fi
    done
fi

if [ -z "$PY_BIN" ]; then
    printf '{}\n'
    exit 0
fi

exec "$PY_BIN" -B "$SCRIPT_DIR/context-headroom-guard.py"
