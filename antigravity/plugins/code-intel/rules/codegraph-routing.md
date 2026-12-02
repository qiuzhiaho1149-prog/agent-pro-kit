---
trigger: always_on
description: "Mandatory CodeGraph causal retrieval, inline MCP schemas, and subagent routing for indexed repositories."
---

# Code Intelligence & Zero-Miss Retrieval

Applies in every repository containing `<root>/.codegraph/` or `codegraph.json` (including resumed, compacted, and subagent turns; `PreInvocation` refreshes `[CodeGraph Ready] CG_ROOT=...` on turn 1 and post-compaction). Skip non-code/strategy workspaces (`.nocodegraph`).

1. **One-Shot Causal Graph First (Even When Filenames Are Known)**:
   - Always pass explicit `projectPath` (or `-p "<CG_ROOT>"`) for the active workspace root (never query unrelated sibling repos).
   - Never blindly read unread `>200`-line source files or chunk-read (`L1-200`, `L201-400`). A `PreToolUse` 1-shot guard redirects broad blind `read_file` calls to CodeGraph first:
     - **MCP (`~5 ms`, ServerName `"code-intel_codegraph"`)** — inline schemas (skip reading `.json` schemas):
       - `codegraph_explore`: `{"projectPath": "<CG_ROOT>", "query": "<symbols_files_or_flow>", "maxFiles": 12?}`
       - `codegraph_node`: `{"projectPath": "<CG_ROOT>", "file": "<path_or_basename>"?, "symbol": "<name>"?, "symbolsOnly": bool?, "includeCode": bool?, "offset": int?, "limit": int?, "line": int?}`
       - `codegraph_callers`: `{"projectPath": "<CG_ROOT>", "symbol": "<name>", "file": "<suffix>"?, "limit": 20?}`
       - `codegraph_impact`: `{"projectPath": "<CG_ROOT>", "symbol": "<name>", "file": "<suffix>"?, "depth": 2?}`
     - **CLI fallback (`code-scout` / `independent-evaluator` / `teamwork_*`, `~300 ms`)**:
       - `CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 "$HOME/.local/bin/codegraph" <explore|node|callers|impact> -p "<CG_ROOT>" ...` (e.g. `node -p "<CG_ROOT>" -f "<file>" --symbols-only`).

2. **Zero-Redundant-Read & Post-Edit Verification**:
   - Treat non-elided, line-numbered `codegraph` slices as already read; call `read_file(StartLine, EndLine)` (`<=250` lines, respecting `800`-line / `46 KB` caps) only before `edit_file` when bodies show `... (gap) ...` or `[stale]`.
   - Before/after modifying shared types, interfaces, or routes: run `codegraph_callers`/`codegraph_impact`, run one scoped `rg -n` only for `[DYNAMIC BOUNDARY]`, reflection, string config keys, or raw `.proto`/SQL, and run the native compiler/test verifier.

3. **Subagent & Swarm Routing**:
   - Never delegate indexed-repo exploration to built-in `research` (lacks MCP/CLI; blocked by `PreToolUse`).
   - Delegate parallel read-only recon (`>=5` files or multi-module tracing) to `code-scout` (`Model: "flash"`, literal `CG_ROOT=...`), and multi-step implementation/verification to `self`.
   - Always set `EnableMCPTools: true` in `define_subagent` on indexed repos.
