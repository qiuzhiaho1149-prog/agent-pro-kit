# Code Intelligence (`code-intel`)

Workspace-isolated causal code navigation, 5ms MCP pool routing, and live multi-agent execution telemetry for Antigravity.

## Architecture

1. **Causal Graph Routing (`rules/codegraph-routing.md` + `agents/code-scout.md`, CodeGraph v1.6.7 Ready)**
   - **5ms MCP Pool First**: Queries `codegraph_explore` / `codegraph_node` / `codegraph_callers` (with `offset` paging) / `codegraph_impact` with explicit `projectPath: "<CG_ROOT>"` and `CODEGRAPH_SYNTH_MIN_INTERVAL_MS=30000` synthesis throttling on edit bursts.
   - **Parallel Reconnaissance (`code-scout`)**: Read-only `flash` subagent supporting `--offset` non-test-first caller paging, `implementations`, `cycles`, and scoped dynamic-boundary (`rg`) checks (all guarded by `PreToolUse`).
   - **Conditional Source Verification (`rules/code-verification.md`, `trigger: glob`)**: Activates only on source files to enforce elision/staleness checks and post-edit impact verification.

2. **Deterministic Workspace Isolation & Auto-Sync (`hooks.json`)**
   - **`PreToolUse` Guard (`scripts/codegraph-guard.sh`)**: Blocks missing or cross-project `projectPath` / `-p` calls while allowing Swarm `share` / `branch` worktrees to reuse their parent repository's index.
   - **`SessionStart` & `PostToolUse` Lifecycle (`scripts/codegraph-lifecycle.sh`)**: Auto-initializes eligible code repositories (skipping pure strategy/document workspaces and `.nocodegraph` roots) and runs debounced incremental background syncs.

3. **All-Projects Live GUI Monitor (`sidecars/monitor/`)**
   - Auxiliary panel (`sidecar://code-intel/monitor/`) displaying all user projects, index metrics, and live Coordinator / Swarm Worker / Subagent execution progress.
