# Official pstack Runtime Adapter — Antigravity

Official upstream `cursor/plugins/pstack` (`~/.gemini/config/pstack-official/`) uses Cursor primitive names. Translate every Cursor reference to Antigravity native tools and paths using this table.

## Tool & Path Mapping

| Cursor Official Primitive | Antigravity Equivalent |
|---|---|
| `~/.cursor/plugins/.../skills/<name>/SKILL.md` | `~/.gemini/config/pstack-official/skills/<name>/SKILL.md` |
| `principle-<title>` leaf skill | `~/.gemini/config/pstack-official/skills/principle-<title>/SKILL.md` |
| `playbooks/<title>.md` | `~/.gemini/config/pstack-official/skills/poteto-mode/playbooks/<title>.md` |
| `poteto-mode/worker.md` | `~/.gemini/config/pstack-official/skills/poteto-mode/worker.md` |
| `~/.cursor/rules/pstack-models.mdc` | `~/.gemini/config/pstack-models.md` |
| `Task` (`poteto-agent` / `generalPurpose`, writable/shell/MCP) | `invoke_subagent` with `TypeName: "self"`, explicit `Model`, and `worker.md` kickoff line |
| `Task` (`readonly: true`, needs shell/tests) | `invoke_subagent` with `TypeName: "independent-evaluator"` (or `"self"` instructed read-only) |
| `Task` (CodeGraph >=5-file recon) | `invoke_subagent` with `TypeName: "code-scout"`, `Model: "flash"`, literal `CG_ROOT` |
| `comment-sicko` | `invoke_subagent` with `TypeName: "comment-sicko"` |
| `isolation: "worktree"` | `Workspace: "share"` on `invoke_subagent` (or explicit `git worktree add`) |
| `Read` / `Edit` / `Write` / `Shell` | `read_file` / `edit_file` / `write_file` / `run_command` |
| `AskQuestion` | `ask_question` |
| `TodoWrite` | `update_steps` (2-6 word steps; use `.audit/<slug>.todo.md` only when multi-session lock tracking is needed) |
| `/loop` / background cadence | `schedule` (`DurationSeconds` or `CronExpression`) |
| Legacy repo `/deslop` alias | Official `no-comments` + `principle-laziness-protocol` + `principle-subtract-before-you-add` |
| New-feature ideation / PRD (inside `poteto-mode`, before `playbooks/feature.md`) | `~/.gemini/config/plugins/pstack/playbooks/product-prd/PLAYBOOK.md` (scales Tier 1 Light / Tier 2 Standard / Tier 3 Full; skip on pure coding/bugs/refactors) |

## Model Tier Mapping

Antigravity `invoke_subagent` accepts `Model` in `{"inherit", "flash_lite", "flash", "pro"}` with no separate effort parameter (omit `@level` suffixes):
- `pro` = Carbon / Neon XHigh (architecture, planning, complex bug/perf, forensics, Tier-B audits)
- `inherit` / `inherit-parent` / `auto` = parent tier (Hydrogen XHigh for parallel coding workers)
- `flash` = fast recon (`code-scout`, `no-comments` / `comment-sicko` pass)

## 4 Hard Anti-Infinite-Loop Circuit Breakers

1. **Max 2 Audit Rounds**: Round 1 performs the scoped review. Round 2 is strictly locked to verifying Round 1 fixes and checking the new diff for new P0 regressions (zero unrelated scope expansion). If still unclosed after Round 2, STOP and escalate to the user.
2. **P0-Only Blocking**: Only reproducible crashes, silent data/math corruption, security/boundary breaches, or broken explicit acceptance criteria backed by run-proof may mark `FAIL` or block. Style, theoretical legacy edge cases, and speculative refactors stay non-blocking `P1/P2` notes.
3. **One-Way Reviewer Isolation**: Read-only auditors (`independent-evaluator`, `interrogate` adversaries, external `codex exec -s read-only` runs) MUST NOT activate `poteto-mode` or dispatch secondary downstream reviews.
4. **CI Gate Admission Bar**: Per official `correct`, promote a pattern into a new CI or linter rule ONLY after it has actually recurred >= 2 times as a P0 defect and with explicit user approval.
