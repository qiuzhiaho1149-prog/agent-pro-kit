---
name: init-codegraph
description: "Initializes or refreshes a local .codegraph/ index with gitignore isolation and telemetry disabled. Use when setting up CodeGraph in a repository."
---

# Initialize Per-Project CodeGraph Index

Use this skill **only** inside actual source-code repositories (never in pure strategy/document workspaces—add `.nocodegraph` at a workspace root to suppress indexing explicitly). `code-intel/hooks.json` auto-initializes eligible Git code repositories (and unified `codegraph.json` multi-worktree hubs) on `SessionStart` and incrementally syncs on `PostToolUse`.

## Layout Modes

1. **Single-Repo Fullstack** (frontend + backend in one repository):
   - Index `<project_root>` directly. CodeGraph automatically links intra-repo symbols and cross-tier HTTP/WS/Queue/Event edges (`client→server` & `server→client`).
2. **Unified Multi-Worktree Project** (one project split across `worktrees/*`, with upstream clones in `repos/*`):
   - **Never** rely on `includeIgnored` alone for `git worktree` directories (`CodeGraph` skips `.git` worktree pointers under `includeIgnored` to avoid duplicates).
   - Create `<project_root>/codegraph.json` (and exclude `codegraph.json` in `.git/info/exclude` if untracked):
     ```json
     {
       "include": ["worktrees/**"],
       "exclude": ["repos/**", "docs/**", "prototypes/**", "audits/**", "notes/**", "sources/**", "**/build/**", "**/.gradle/**", "**/node_modules/**", "**/vendor/**"]
     }
     ```
   - This indexes all active frontend & backend `worktrees/*` into **one unified `<project_root>/.codegraph/codegraph.db`** with cross-tier edges intact and zero duplicate `repos/*` noise. Remove any old per-worktree `worktrees/*/.codegraph` directories.

## Steps

1. **Verify Target Root & Active Locks**:
   - Confirm `<target_repo>` is a writable project directory with production code (or `codegraph.json`), and is **not** `$HOME`, `~/.config`, or `~/Documents/Antigravity`.
   - Check `<target_repo>/.codegraph-init.lock`: wait if a live `init` PID is active.
2. **Ensure Git Excludes Index Artifacts Cleanly**:
   - Append `.codegraph/` and `.codegraph-init.lock/` (plus `codegraph.json` if keeping local config untracked) to `$(git -C "<target_repo>" rev-parse --git-path info/exclude)` so `git status` stays clean.
3. **Build or Sync Local Index (Telemetry & Update Check Off)**:
   - Initial build:
     ```bash
     CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 "$HOME/.local/bin/codegraph" init --yes "<target_repo>"
     ```
   - Incremental sync:
     ```bash
     CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 "$HOME/.local/bin/codegraph" sync -q "<target_repo>"
     ```
4. **Verify Health**:
   - Run `CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 "$HOME/.local/bin/codegraph" status "<target_repo>"` and confirm `git -C "<target_repo>" status --porcelain` shows zero untracked index files.
