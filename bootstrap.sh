#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${AGENT_PRO_KIT_REPO:-https://github.com/qiuzhiaho1149-prog/agent-pro-kit.git}"
INSTALL_DIR="${AGENT_PRO_KIT_DIR:-$HOME/.local/share/agent-pro-kit}"

if ! command -v git >/dev/null 2>&1; then
  echo "ERROR: git is required. On macOS, run: xcode-select --install" >&2
  exit 1
fi

mkdir -p "$(dirname "$INSTALL_DIR")"
if [[ -d "$INSTALL_DIR/.git" ]]; then
  echo "Updating existing kit in $INSTALL_DIR ..."
  git -C "$INSTALL_DIR" pull --ff-only
else
  rm -rf "$INSTALL_DIR"
  echo "Cloning $REPO_URL into $INSTALL_DIR ..."
  git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
fi

"$INSTALL_DIR/install.sh" "$@"

DRY_RUN=0
for arg in "$@"; do
  if [[ "$arg" == "--dry-run" || "$arg" == "-h" || "$arg" == "--help" ]]; then
    DRY_RUN=1
  fi
done

if [[ "$DRY_RUN" -eq 0 ]]; then
  "$INSTALL_DIR/verify.sh"
fi
