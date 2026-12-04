#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

DRY_RUN=0
AGY_MODE="auto"
CODEX_MODE="auto"
CLAUDE_MODE="auto"
EXPLICIT_TARGET=0
WITH_MCP=0
WITH_HYGIENE=1
WITH_LAUNCHCTL=1

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Targets (default: auto-detect installed tools; falls back to Antigravity on fresh machines):
  --all             Install Antigravity, Codex, and Claude Code alignment together.
  --antigravity     Install Antigravity config, plugins, skills, and hooks.
  --no-antigravity  Skip Antigravity even if ~/.gemini or /Applications/Antigravity.app exists.
  --codex           Install Codex alignment (~/.codex/AGENTS.md, skills, models).
  --with-codex      Alias for --codex.
  --no-codex        Skip Codex alignment even if ~/.codex exists.
  --claude          Install Claude Code alignment (~/.claude/{CLAUDE.md,rules,agents,skills}).
  --with-claude     Alias for --claude.
  --no-claude       Skip Claude Code alignment even if ~/.claude exists.

Extras:
  --with-mcp        Merge optional Google Colab MCP into ~/.gemini/config/mcp_config.json.
  --no-hygiene      Skip installing the 12h macOS LaunchAgent hygiene job.
  --no-launchctl    Render the LaunchAgent plist without running launchctl bootstrap.
  --dry-run         Show what would be installed without writing anything.
  -h, --help        Show this help message.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --all)
      EXPLICIT_TARGET=1
      AGY_MODE="yes"
      CODEX_MODE="yes"
      CLAUDE_MODE="yes"
      shift
      ;;
    --antigravity) EXPLICIT_TARGET=1; AGY_MODE="yes"; shift ;;
    --no-antigravity) AGY_MODE="no"; shift ;;
    --codex|--with-codex) EXPLICIT_TARGET=1; CODEX_MODE="yes"; shift ;;
    --no-codex) CODEX_MODE="no"; shift ;;
    --claude|--with-claude) EXPLICIT_TARGET=1; CLAUDE_MODE="yes"; shift ;;
    --no-claude) CLAUDE_MODE="no"; shift ;;
    --with-mcp) WITH_MCP=1; shift ;;
    --no-hygiene) WITH_HYGIENE=0; shift ;;
    --no-launchctl) WITH_LAUNCHCTL=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

pick_python() {
  local cand
  for cand in \
    "$HOME/.local/bin/python3" \
    "/opt/homebrew/bin/python3" \
    "/usr/local/bin/python3" \
    "/Library/Developer/CommandLineTools/usr/bin/python3" \
    "/usr/bin/python3" \
    "$(command -v python3 2>/dev/null || true)"; do
    if [[ -n "$cand" && -x "$cand" ]] && "$cand" --version >/dev/null 2>&1; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  return 1
}

PY_BIN="$(pick_python || true)"
if [[ -z "$PY_BIN" ]]; then
  echo "ERROR: Python 3 is required but was not found on PATH." >&2
  exit 1
fi

CODEGRAPH_BIN=""
if [[ -x "$HOME/.codegraph/current/bin/codegraph" ]]; then
  CODEGRAPH_BIN="$HOME/.codegraph/current/bin/codegraph"
else
  CODEGRAPH_BIN="$(command -v codegraph 2>/dev/null || true)"
  if [[ -z "$CODEGRAPH_BIN" ]]; then
    CODEGRAPH_BIN="$HOME/.local/bin/codegraph"
  fi
fi

INSTALL_ANTIGRAVITY=0
INSTALL_CODEX=0
INSTALL_CLAUDE=0

if [[ "$EXPLICIT_TARGET" -eq 1 ]]; then
  [[ "$AGY_MODE" == "yes" ]] && INSTALL_ANTIGRAVITY=1
  [[ "$CODEX_MODE" == "yes" ]] && INSTALL_CODEX=1
  [[ "$CLAUDE_MODE" == "yes" ]] && INSTALL_CLAUDE=1
else
  if [[ "$AGY_MODE" != "no" ]] && [[ -d "$HOME/.gemini" || -d "/Applications/Antigravity.app" ]]; then
    INSTALL_ANTIGRAVITY=1
  fi
  if [[ "$CODEX_MODE" != "no" ]] && { [[ -d "$HOME/.codex" ]] || command -v codex >/dev/null 2>&1; }; then
    INSTALL_CODEX=1
  fi
  if [[ "$CLAUDE_MODE" != "no" ]] && { [[ -d "$HOME/.claude" ]] || command -v claude >/dev/null 2>&1; }; then
    INSTALL_CLAUDE=1
  fi
  if [[ "$INSTALL_ANTIGRAVITY" -eq 0 && "$INSTALL_CODEX" -eq 0 && "$INSTALL_CLAUDE" -eq 0 ]]; then
    if [[ "$AGY_MODE" != "no" ]]; then
      INSTALL_ANTIGRAVITY=1
    fi
  fi
fi

if [[ "$INSTALL_ANTIGRAVITY" -eq 0 && "$INSTALL_CODEX" -eq 0 && "$INSTALL_CLAUDE" -eq 0 ]]; then
  echo "ERROR: No target selected (all targets disabled)." >&2
  exit 2
fi

GEMINI_CFG="$HOME/.gemini/config"
LOCAL_BIN="$HOME/.local/bin"
TS_UTC="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="$HOME/.gemini/backups/agent-pro-kit-$TS_UTC"
BACKED_UP=0

backup_if_exists() {
  local src="$1"
  local rel="$2"
  if [[ -e "$src" || -L "$src" ]]; then
    mkdir -p "$BACKUP_DIR/$(dirname "$rel")"
    cp -PR "$src" "$BACKUP_DIR/$rel"
    BACKED_UP=1
  fi
}

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[DRY-RUN] Source repo        : $SCRIPT_DIR"
  echo "[DRY-RUN] Target HOME        : $HOME"
  echo "[DRY-RUN] Python3            : $PY_BIN"
  echo "[DRY-RUN] CodeGraph          : $CODEGRAPH_BIN"
  echo "[DRY-RUN] Install Antigravity: $INSTALL_ANTIGRAVITY"
  echo "[DRY-RUN] Install Codex      : $INSTALL_CODEX"
  echo "[DRY-RUN] Install Claude Code: $INSTALL_CLAUDE"
  echo "[DRY-RUN] Merge Colab MCP    : $WITH_MCP"
  echo "[DRY-RUN] macOS 12h hygiene  : $WITH_HYGIENE (launchctl=$WITH_LAUNCHCTL)"
  echo "[DRY-RUN] Backup dir         : $BACKUP_DIR"
  exit 0
fi

# 1. Back up existing files that will be replaced or merged
backup_if_exists "$GEMINI_CFG/pstack-adapters" "gemini/pstack-adapters"
if [[ "$INSTALL_ANTIGRAVITY" -eq 1 ]]; then
  backup_if_exists "$GEMINI_CFG/GEMINI.md" "gemini/GEMINI.md"
  backup_if_exists "$GEMINI_CFG/pstack-models.md" "gemini/pstack-models.md"
  backup_if_exists "$GEMINI_CFG/config.json" "gemini/config.json"
  backup_if_exists "$GEMINI_CFG/mcp_config.json" "gemini/mcp_config.json"
  backup_if_exists "$GEMINI_CFG/plugins/core-harness" "gemini/plugins/core-harness"
  backup_if_exists "$GEMINI_CFG/plugins/code-intel" "gemini/plugins/code-intel"
  backup_if_exists "$GEMINI_CFG/plugins/pstack" "gemini/plugins/pstack"
fi
if [[ "$INSTALL_CODEX" -eq 1 ]]; then
  backup_if_exists "$HOME/.codex/AGENTS.md" "codex/AGENTS.md"
  backup_if_exists "$HOME/.codex/pstack-models.md" "codex/pstack-models.md"
fi
if [[ "$INSTALL_CLAUDE" -eq 1 ]]; then
  backup_if_exists "$HOME/.claude/CLAUDE.md" "claude/CLAUDE.md"
  backup_if_exists "$HOME/.claude/rules/pstack-router.md" "claude/rules/pstack-router.md"
  backup_if_exists "$HOME/.claude/rules/pstack-models.md" "claude/rules/pstack-models.md"
fi

# 2. Always install shared read-only core assets (used by Antigravity, Codex, and Claude Code)
mkdir -p "$GEMINI_CFG/plugins/pstack/playbooks" "$GEMINI_CFG/skills"

rm -rf "$GEMINI_CFG/pstack-adapters"
cp -R "$SCRIPT_DIR/antigravity/pstack-adapters" "$GEMINI_CFG/pstack-adapters"

rm -rf "$GEMINI_CFG/pstack-official"
cp -R "$SCRIPT_DIR/antigravity/pstack-official" "$GEMINI_CFG/pstack-official"

rm -rf "$GEMINI_CFG/plugins/pstack/playbooks/product-prd"
cp -R "$SCRIPT_DIR/antigravity/plugins/pstack/playbooks/product-prd" \
  "$GEMINI_CFG/plugins/pstack/playbooks/product-prd"

for sname in ui-director optical-sdf-ui protagonist-story-site; do
  rm -rf "$GEMINI_CFG/skills/$sname"
  cp -R "$SCRIPT_DIR/antigravity/skills/$sname" "$GEMINI_CFG/skills/$sname"
done
rm -rf "$GEMINI_CFG/skills/product-prd"

# 3. Antigravity installation (only when enabled)
if [[ "$INSTALL_ANTIGRAVITY" -eq 1 ]]; then
  mkdir -p "$GEMINI_CFG/plugins" "$LOCAL_BIN"

  cp "$SCRIPT_DIR/antigravity/GEMINI.md" "$GEMINI_CFG/GEMINI.md"
  cp "$SCRIPT_DIR/antigravity/pstack-models.md" "$GEMINI_CFG/pstack-models.md"

  for pname in core-harness code-intel pstack; do
    rm -rf "$GEMINI_CFG/plugins/$pname"
    cp -R "$SCRIPT_DIR/antigravity/plugins/$pname" "$GEMINI_CFG/plugins/$pname"
  done

  "$PY_BIN" - "$GEMINI_CFG/plugins/code-intel/mcp_config.json" "$CODEGRAPH_BIN" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
txt = p.read_text(encoding="utf-8").replace("__CODEGRAPH_BIN__", sys.argv[2])
p.write_text(txt, encoding="utf-8")
PY

  ln -sfn "$GEMINI_CFG/pstack-official/skills/poteto-mode/worker.md" \
    "$GEMINI_CFG/plugins/pstack/skills/poteto-mode/worker.md"

  chmod +x \
    "$GEMINI_CFG/plugins/core-harness/scripts/"*.sh \
    "$GEMINI_CFG/plugins/core-harness/scripts/"*.py \
    "$GEMINI_CFG/plugins/code-intel/scripts/"*.sh \
    "$GEMINI_CFG/plugins/code-intel/scripts/"*.py

  cp "$SCRIPT_DIR/tools/antigravity-hook-check" "$LOCAL_BIN/antigravity-hook-check"
  cp "$SCRIPT_DIR/tools/antigravity-hygiene" "$LOCAL_BIN/antigravity-hygiene"
  chmod +x "$LOCAL_BIN/antigravity-hook-check" "$LOCAL_BIN/antigravity-hygiene"

  CODEX_APP_BIN="/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
  if [[ -x "$CODEX_APP_BIN" && ! -e "$LOCAL_BIN/codex" && ! -L "$LOCAL_BIN/codex" ]]; then
    ln -s "$CODEX_APP_BIN" "$LOCAL_BIN/codex"
  fi
  if [[ -x "$HOME/.codegraph/current/bin/codegraph" && ! -e "$LOCAL_BIN/codegraph" && ! -L "$LOCAL_BIN/codegraph" ]]; then
    ln -s "$HOME/.codegraph/current/bin/codegraph" "$LOCAL_BIN/codegraph"
  fi
  if [[ -L "$LOCAL_BIN/codegraph" ]]; then
    CODEGRAPH_BIN="$LOCAL_BIN/codegraph"
  fi

  "$PY_BIN" - "$GEMINI_CFG/config.json" <<'PY'
import json, os, stat, sys
from pathlib import Path

cfg_path = Path(sys.argv[1])
cfg = {}
mode = 0o600
if cfg_path.is_file():
    mode = stat.S_IMODE(cfg_path.stat().st_mode)
    raw = cfg_path.read_text(encoding="utf-8").strip()
    if raw:
        cfg = json.loads(raw)

plugins = cfg.setdefault("plugins", {})
for pname in ("core-harness", "pstack", "code-intel"):
    entry = plugins.get(pname)
    if not isinstance(entry, dict):
        entry = {}
    entry["enabled"] = True
    plugins[pname] = entry

tmp = cfg_path.with_name(f".{cfg_path.name}.{os.getpid()}.tmp")
tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
os.chmod(tmp, mode)
os.replace(tmp, cfg_path)
PY

  if [[ "$WITH_MCP" -eq 1 ]]; then
    "$PY_BIN" - "$GEMINI_CFG/mcp_config.json" "$SCRIPT_DIR/antigravity/mcp_config.template.json" <<'PY'
import json, os, sys
from pathlib import Path

dst = Path(sys.argv[1])
tmpl = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
cur = {}
if dst.is_file():
    raw = dst.read_text(encoding="utf-8").strip()
    if raw:
        cur = json.loads(raw)

servers = cur.setdefault("mcpServers", {})
for k, v in (tmpl.get("mcpServers") or {}).items():
    servers.setdefault(k, v)

tmp = dst.with_name(f".{dst.name}.{os.getpid()}.tmp")
tmp.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
os.replace(tmp, dst)
PY
  fi

  PLIST_PATH="$HOME/Library/LaunchAgents/com.antigravity.hygiene.plist"
  if [[ "$WITH_HYGIENE" -eq 1 && "$(uname -s)" == "Darwin" ]]; then
    mkdir -p "$HOME/Library/LaunchAgents" "$HOME/.gemini/antigravity"
    "$PY_BIN" - "$SCRIPT_DIR/tools/com.antigravity.hygiene.plist.tmpl" "$PLIST_PATH" "$PY_BIN" "$HOME" <<'PY'
import sys
from pathlib import Path
txt = Path(sys.argv[1]).read_text(encoding="utf-8")
txt = txt.replace("__PYTHON3_BIN__", sys.argv[3]).replace("__HOME__", sys.argv[4])
Path(sys.argv[2]).write_text(txt, encoding="utf-8")
PY
    plutil -lint "$PLIST_PATH" >/dev/null
    if [[ "$WITH_LAUNCHCTL" -eq 1 ]]; then
      UID_NUM="$(id -u)"
      launchctl bootout "gui/$UID_NUM/com.antigravity.hygiene" 2>/dev/null || true
      launchctl bootstrap "gui/$UID_NUM" "$PLIST_PATH"
    fi
  fi
fi

# 4. Codex alignment (AGENTS.md, pstack-models.md, 59 + 3 UI skill symlinks)
if [[ "$INSTALL_CODEX" -eq 1 ]]; then
  mkdir -p "$HOME/.codex/skills"
  cp "$SCRIPT_DIR/codex/AGENTS.md" "$HOME/.codex/AGENTS.md"
  cp "$SCRIPT_DIR/codex/pstack-models.md" "$HOME/.codex/pstack-models.md"

  "$PY_BIN" - "$HOME/.codex/skills" "$GEMINI_CFG/pstack-official/skills" "$GEMINI_CFG/skills" <<'PY'
import os, sys
from pathlib import Path

codex_skills = Path(sys.argv[1])
official_skills = Path(sys.argv[2])
extra_skills = Path(sys.argv[3])

for item in codex_skills.iterdir():
    if item.is_symlink():
        target = os.readlink(item)
        if "pstack-official/skills" in target or ".gemini/config/skills/" in target:
            item.unlink()

for skill_dir in sorted(official_skills.iterdir()):
    if skill_dir.is_dir() and (skill_dir / "SKILL.md").is_file():
        link = codex_skills / skill_dir.name
        if link.exists() and not link.is_symlink():
            continue
        if link.is_symlink():
            link.unlink()
        link.symlink_to(skill_dir)

for sname in ("ui-director", "optical-sdf-ui", "protagonist-story-site"):
    src = extra_skills / sname
    if src.is_dir() and (src / "SKILL.md").is_file():
        link = codex_skills / sname
        if link.exists() and not link.is_symlink():
            continue
        if link.is_symlink():
            link.unlink()
        link.symlink_to(src)

prd_link = codex_skills / "product-prd"
if prd_link.is_symlink():
    prd_link.unlink()
PY
fi

# 5. Claude Code alignment (CLAUDE.md, rules, agents, 59 + 2 skill symlinks)
if [[ "$INSTALL_CLAUDE" -eq 1 ]]; then
  mkdir -p "$HOME/.claude/rules" "$HOME/.claude/agents" "$HOME/.claude/skills"
  cp "$SCRIPT_DIR/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
  cp "$SCRIPT_DIR/claude/rules/pstack-router.md" "$HOME/.claude/rules/pstack-router.md"
  cp "$SCRIPT_DIR/claude/rules/pstack-models.md" "$HOME/.claude/rules/pstack-models.md"
  cp "$SCRIPT_DIR/claude/agents/independent-evaluator.md" "$HOME/.claude/agents/independent-evaluator.md"
  cp "$SCRIPT_DIR/claude/agents/comment-sicko.md" "$HOME/.claude/agents/comment-sicko.md"

  "$PY_BIN" - "$HOME/.claude/skills" "$GEMINI_CFG/pstack-official/skills" "$GEMINI_CFG/skills" <<'PY'
import os, sys
from pathlib import Path

claude_skills = Path(sys.argv[1])
official_skills = Path(sys.argv[2])
extra_skills = Path(sys.argv[3])

for item in claude_skills.iterdir():
    if item.is_symlink():
        target = os.readlink(item)
        if "pstack-official/skills" in target or ".gemini/config/skills/" in target:
            item.unlink()

for skill_dir in sorted(official_skills.iterdir()):
    if skill_dir.is_dir() and (skill_dir / "SKILL.md").is_file():
        link = claude_skills / skill_dir.name
        if link.exists() and not link.is_symlink():
            continue
        if link.is_symlink():
            link.unlink()
        link.symlink_to(skill_dir)

for sname in ("ui-director", "optical-sdf-ui", "protagonist-story-site"):
    src = extra_skills / sname
    if src.is_dir() and (src / "SKILL.md").is_file():
        link = claude_skills / sname
        if link.exists() and not link.is_symlink():
            continue
        if link.is_symlink():
            link.unlink()
        link.symlink_to(src)

prd_link = claude_skills / "product-prd"
if prd_link.is_symlink():
    prd_link.unlink()
PY
fi

echo "=== agent-pro-kit installed ==="
echo "Shared core   : $GEMINI_CFG/pstack-official + nested product-prd"
echo "Antigravity   : $([[ "$INSTALL_ANTIGRAVITY" -eq 1 ]] && echo "installed" || echo "skipped")"
echo "Codex         : $([[ "$INSTALL_CODEX" -eq 1 ]] && echo "installed ($HOME/.codex)" || echo "skipped")"
echo "Claude Code   : $([[ "$INSTALL_CLAUDE" -eq 1 ]] && echo "installed ($HOME/.claude)" || echo "skipped")"
if [[ "$BACKED_UP" -eq 1 ]]; then
  echo "Backup saved  : $BACKUP_DIR"
fi
if [[ "$INSTALL_ANTIGRAVITY" -eq 1 ]]; then
  if [[ ! -x "$CODEGRAPH_BIN" ]]; then
    echo "Notice        : 'codegraph' CLI not found at $CODEGRAPH_BIN."
    echo "                Install it via: npm i -g @colbymchenry/codegraph"
  fi
  if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
    echo "Notice        : Add '$LOCAL_BIN' to your PATH in ~/.zshrc"
  fi
fi
echo "Next steps    : Run $SCRIPT_DIR/verify.sh and restart your AI client(s)."
