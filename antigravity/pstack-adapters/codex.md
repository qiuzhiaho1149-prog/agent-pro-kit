# Official pstack Runtime Adapter — Codex

Official upstream `cursor/plugins/pstack` is exposed to Codex via `~/.codex/skills/` symlinks into `~/.gemini/config/pstack-official/skills/`. Translate every Cursor reference to Codex native tools using this table.

## Tool & Path Mapping

| Cursor Official Primitive | Codex Equivalent |
|---|---|
| `skills/<name>/SKILL.md` | `~/.codex/skills/<name>/SKILL.md` |
| `principle-<title>` leaf skill | `~/.codex/skills/principle-<title>/SKILL.md` |
| `playbooks/<title>.md` | `~/.codex/skills/poteto-mode/playbooks/<title>.md` |
| `poteto-mode/worker.md` | `~/.codex/skills/poteto-mode/worker.md` |
| `~/.cursor/rules/pstack-models.mdc` | `~/.codex/pstack-models.md` and `~/.codex/AGENTS.md` |
| `Task` (`run_in_background: true`) | `spawn_agent` (`fork_context: false` for blind reviewers/candidates) |
| Wait / Steer / Stop agent | `wait_agent` / `close_agent` or `interrupt_agent` |
| `Read` / `Shell` / `Search` | `shell` (`cat`, `rg`, `fd`, `curl`) |
| `Edit` / `Write` | `apply_patch` |
| `WebSearch` | `web_search` |
| `AskQuestion` | `request_user_input` in Plan mode, plain text otherwise |
| `TodoWrite` | `update_plan` |
| Session transcripts | `~/.codex/sessions/YYYY/MM/DD/*.jsonl` (via `state_*.sqlite` `threads.rollout_path`) |
| New-feature ideation / PRD (inside `poteto-mode`, before `playbooks/feature.md`) | `~/.gemini/config/plugins/pstack/playbooks/product-prd/PLAYBOOK.md` (scales Tier 1 Light / Tier 2 Standard / Tier 3 Full; skip on pure coding/bugs/refactors) |

## Model Mapping

Read configured Codex slugs and reasoning effort from `~/.codex/pstack-models.md` and `~/.codex/AGENTS.md` (primary: `gpt-6.2-astra @ultra`; diverse panel: `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`). Pass `model` and `reasoning_effort` only when exposed by `spawn_agent`.

## 4 Hard Anti-Infinite-Loop Circuit Breakers

1. **Max 2 Audit Rounds**: Round 1 performs the scoped review. Round 2 checks ONLY Round 1 fixes plus whether the fix diff introduced a new P0 regression (no new unrelated edge cases in Round 2). If unresolved after Round 2, STOP and hand back to the user.
2. **P0-Only Blocking**: Only reproducible crashes, silent data/math corruption, security/boundary violations, or broken explicit acceptance criteria backed by concrete reproduction/command proof can mark `FAIL`. Theoretical legacy-version risks, style, and speculative refactors stay non-blocking `P1/P2` notes.
3. **One-Way Reviewer Isolation**: Whenever Codex runs as a read-only auditor (`-s read-only`, or asked to review/audit/interrogate), DO NOT enter `poteto-mode` and DO NOT dispatch secondary external reviews (e.g. DeepSeek Flash). Deliver one bounded verdict directly.
4. **CI Gate Admission Bar**: Promote a pattern into a new CI or linter rule ONLY after it has actually recurred >= 2 times as a P0 defect and with explicit user approval.
