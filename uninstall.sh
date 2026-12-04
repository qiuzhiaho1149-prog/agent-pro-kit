#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
WITH_LAUNCHCTL=1

usage() {
  cat <<'EOF'
Usage: ./uninstall.sh [options]

Options:
  --dry-run       Show what would be removed without modifying disk.
  --no-launchctl  Remove plist without running launchctl bootout.
  -h, --help      Show this help message.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --no-launchctl) WITH_LAUNCHCTL=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

GEMINI_CFG="$HOME/.gemini/config"
PLIST_PATH="$HOME/Library/LaunchAgents/com.antigravity.hygiene.plist"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] Would unload & remove: $PLIST_PATH"
  echo "[DRY-RUN] Would unregister plugins core-harness, pstack, code-intel in $GEMINI_CFG/config.json"
  echo "[DRY-RUN] Would remove kit plugins, skills, pstack-official, pstack-adapters, GEMINI.md, pstack-models.md"
  echo "[DRY-RUN] Would remove $HOME/.local/bin/{antigravity-hook-check,antigravity-hygiene}"
  echo "[DRY-RUN] Would remove pstack-official symlinks in $HOME/.codex/skills/"
  echo "[DRY-RUN] Would remove kit CLAUDE.md, pstack rules/agents, and kit symlinks in $HOME/.claude/skills/"
  exit 0
fi

if [[ -f "$PLIST_PATH" ]]; then
  if [[ "$WITH_LAUNCHCTL" -eq 1 && "$(uname -s)" == "Darwin" ]]; then
    launchctl bootout "gui/$(id -u)/com.antigravity.hygiene" 2>/dev/null || true
  fi
  rm -f "$PLIST_PATH"
fi

if [[ -f "$GEMINI_CFG/config.json" ]]; then
  python3 - "$GEMINI_CFG/config.json" <<'PY'
import json, os, stat, sys
from pathlib import Path

cfg_path = Path(sys.argv[1])
mode = stat.S_IMODE(cfg_path.stat().st_mode)
raw = cfg_path.read_text(encoding="utf-8").strip()
if not raw:
    sys.exit(0)
cfg = json.loads(raw)
plugins = cfg.get("plugins")
if isinstance(plugins, dict):
    for pname in ("core-harness", "pstack", "code-intel"):
        plugins.pop(pname, None)

tmp = cfg_path.with_name(f".{cfg_path.name}.{os.getpid()}.tmp")
tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
os.chmod(tmp, mode)
os.replace(tmp, cfg_path)
PY
fi

rm -f "$GEMINI_CFG/GEMINI.md" "$GEMINI_CFG/pstack-models.md"
rm -rf \
  "$GEMINI_CFG/pstack-adapters" \
  "$GEMINI_CFG/pstack-official" \
  "$GEMINI_CFG/plugins/core-harness" \
  "$GEMINI_CFG/plugins/code-intel" \
  "$GEMINI_CFG/plugins/pstack" \
  "$GEMINI_CFG/skills/ui-director" \
  "$GEMINI_CFG/skills/optical-sdf-ui" \
  "$GEMINI_CFG/skills/protagonist-story-site" \
  "$GEMINI_CFG/skills/product-prd" \
  "$HOME/.local/bin/antigravity-hook-check" \
  "$HOME/.local/bin/antigravity-hygiene"

if [[ -d "$HOME/.codex/skills" ]]; then
  python3 - "$HOME/.codex/skills" <<'PY'
import os, sys
from pathlib import Path
for item in Path(sys.argv[1]).iterdir():
    if item.is_symlink():
        tgt = os.readlink(item)
        if "pstack-official/skills" in tgt or ".gemini/config/skills/" in tgt or tgt.endswith("/skills/product-prd"):
            item.unlink()
PY
fi

if [[ -d "$HOME/.claude" ]]; then
  if [[ -f "$HOME/.claude/CLAUDE.md" ]] && head -n 1 "$HOME/.claude/CLAUDE.md" | grep -qx "# Global Operating Principles"; then
    rm -f "$HOME/.claude/CLAUDE.md"
  fi
  rm -f \
    "$HOME/.claude/rules/pstack-router.md" \
    "$HOME/.claude/rules/pstack-models.md" \
    "$HOME/.claude/agents/independent-evaluator.md" \
    "$HOME/.claude/agents/comment-sicko.md"
  if [[ -d "$HOME/.claude/skills" ]]; then
    python3 - "$HOME/.claude/skills" <<'PY'
import os, sys
from pathlib import Path
for item in Path(sys.argv[1]).iterdir():
    if item.is_symlink():
        tgt = os.readlink(item)
        if "pstack-official/skills" in tgt or ".gemini/config/skills/" in tgt:
            item.unlink()
PY
  fi
fi

echo "=== agent-pro-kit uninstalled ==="
echo "User settings in config.json, ~/.codex/skills/.system, and custom ~/.claude files were preserved."
if compgen -G "$HOME/.gemini/backups/*-pro-kit-*" >/dev/null; then
  echo "Previous backups remain in: $HOME/.gemini/backups/"
fi
