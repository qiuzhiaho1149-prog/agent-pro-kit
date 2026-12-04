---
trigger: always_on
description: "Mandatory CodeGraph causal retrieval, inline MCP schemas, and subagent routing for indexed repositories."
---

# CodeGraph Routing

Applies in repos with `<root>/.codegraph/` or `codegraph.json` (skip `.nocodegraph`). Always pass explicit `projectPath` / `-p "<CG_ROOT>"` for the active repo.

1. **Graph First** (`PreToolUse` redirects blind `>200L` reads):
   - **MCP (`~5ms`, ServerName `"code-intel_codegraph"`)**:
     - `codegraph_explore`: `{"projectPath": "<CG_ROOT>", "query": "<symbols_or_flow>", "maxFiles": 12?}`
     - `codegraph_node`: `{"projectPath": "<CG_ROOT>", "file": "<path>"?, "symbol": "<name>"?, "symbolsOnly": bool?, "includeCode": bool?, "offset": int?, "limit": int?, "line": int?}`
     - `codegraph_callers`: `{"projectPath": "<CG_ROOT>", "symbol": "<name>", "file": "<suffix>"?, "limit": 20?, "offset": int?}`
     - `codegraph_impact`: `{"projectPath": "<CG_ROOT>", "symbol": "<name>", "file": "<suffix>"?, "depth": 2?}`
   - **CLI fallback (`code-scout` / `independent-evaluator`)**: `CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 "$HOME/.local/bin/codegraph" <explore|node|callers|impact|implementations|cycles> -p "<CG_ROOT>" ...`
2. **Reads & Edits**: Treat non-elided slices as read; `read_file` (`<=250L`) only for `... (gap) ...` / `[stale]`. Around shared-interface edits: run `callers`/`impact`, 1 scoped `rg -n` only for `[DYNAMIC BOUNDARY]`/string keys/`.proto`/SQL, then native compiler/tests.
3. **Subagents**: Never use `research` on indexed repos. Use `code-scout` (`Model: "flash"`, literal `CG_ROOT`) for `>=5`-file recon, `self` for edits, and `EnableMCPTools: true` in `define_subagent`.
