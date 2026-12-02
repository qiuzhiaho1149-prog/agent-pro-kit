#!/bin/sh
set -eu

INPUT="$(cat)"
case "$INPUT" in
  *'"toolCall"'*)
    case "$INPUT" in
      *[Cc][Oo][Dd][Ee][Gg][Rr][Aa][Pp][Hh]*|*define_subagent*|*'"read_file"'*|*'"invoke_subagent"'*|*\\u00*)
        ;;
      *)
        printf '{"decision":"allow"}\n'
        exit 0
        ;;
    esac
    ;;
esac

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PY_BIN="/usr/bin/python3"
[ -x "$PY_BIN" ] || PY_BIN="python3"
printf '%s' "$INPUT" | exec "$PY_BIN" "$SCRIPT_DIR/codegraph-guard.py"
