#!/bin/sh
set -eu

INPUT="$(cat)"
case "$INPUT" in
  *'"PostToolUse"'*)
    case "$INPUT" in
      *'"write_file"'*|*'"edit_file"'*)
        ;;
      *'"CommandLine"'*)
        case "$INPUT" in
          *clone*|*worktree*|*checkout*|*switch*|*merge*|*pull*|*reset*|*rebase*|*cherry-pick*|*stash*|*apply*|*restore*|*revert*|*clean*|*mv*|*rm*|*protoc*|*buf*|*codegen*)
            ;;
          *)
            printf '{}\n'
            exit 0
            ;;
        esac
        ;;
    esac
    ;;
esac

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PY_BIN="/usr/bin/python3"
[ -x "$PY_BIN" ] || PY_BIN="python3"
printf '%s' "$INPUT" | exec "$PY_BIN" "$SCRIPT_DIR/codegraph-lifecycle.py"
