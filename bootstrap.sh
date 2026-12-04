#!/usr/bin/env bash
set -euo pipefail

REPO_SLUG="${AGENT_PRO_KIT_SLUG:-qiuzhiaho1149-prog/agent-pro-kit}"
REPO_BRANCH="${AGENT_PRO_KIT_BRANCH:-main}"
REPO_URL="${AGENT_PRO_KIT_REPO:-https://github.com/$REPO_SLUG.git}"
TAR_URL="https://codeload.github.com/$REPO_SLUG/tar.gz/refs/heads/$REPO_BRANCH"
INSTALL_DIR="${AGENT_PRO_KIT_DIR:-$HOME/.local/share/agent-pro-kit}"

refresh_via_tarball() {
  local tmp_stage
  tmp_stage="$(mktemp -d)"
  trap 'rm -rf "$tmp_stage"' RETURN
  echo "Fetching tarball $TAR_URL ..."
  curl -fsSL --retry 2 --connect-timeout 10 "$TAR_URL" -o "$tmp_stage/kit.tar.gz"
  mkdir -p "$tmp_stage/src"
  tar -xzf "$tmp_stage/kit.tar.gz" -C "$tmp_stage/src" --strip-components=1
  rm -rf "$INSTALL_DIR"
  mkdir -p "$(dirname "$INSTALL_DIR")"
  mv "$tmp_stage/src" "$INSTALL_DIR"
}

mkdir -p "$(dirname "$INSTALL_DIR")"
if [[ -d "$INSTALL_DIR/.git" ]] && command -v git >/dev/null 2>&1; then
  echo "Updating existing kit in $INSTALL_DIR ..."
  if ! git -C "$INSTALL_DIR" pull --ff-only; then
    echo "Git pull failed; falling back to tarball refresh ..."
    refresh_via_tarball
  fi
elif command -v git >/dev/null 2>&1; then
  rm -rf "$INSTALL_DIR"
  echo "Cloning $REPO_URL into $INSTALL_DIR ..."
  if ! git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"; then
    rm -rf "$INSTALL_DIR"
    echo "Git clone failed; falling back to codeload tarball ..."
    refresh_via_tarball
  fi
else
  refresh_via_tarball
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
