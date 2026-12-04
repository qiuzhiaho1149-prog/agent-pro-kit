# pstack Front-Door & Anti-Loop Policy (Claude Code)

Shared cold library: `~/.gemini/config/pstack-official/` (`59` skills, `22` playbooks, `24` principles; symlinked at `~/.claude/skills/*`). Translate Cursor names via `~/.gemini/config/pstack-official/docs/harness/claude-code.md` and `~/.claude/rules/pstack-models.md`.

## 1. Semantic Pre-Judgment (Decide Before Reading Any Skill)

- **One-Way Reviewer Isolation (Highest Priority)**: Read-only auditors (`Explore`, `independent-evaluator`, `interrogate`) NEVER enter `poteto-mode` and NEVER dispatch secondary reviews.
- **Plain Speech Default (`bro` + `unslop`)**: Apply to EVERY reply, including Direct Pass: plain human language, one idea per sentence, concrete mechanisms/numbers, zero filler or AI buzzwords; use `~/.claude/skills/bro/SKILL.md` to simplify dense text and `~/.claude/skills/unslop/SKILL.md` before shipping docs/PRDs.
- **Direct Pass (0 reads)**: Q&A, status/git/log lookup, or obvious single-file edits -> act and verify directly.
- **Clarity Gate**: Ambiguous/broad goals or prompt/scope refinement -> read `~/.claude/skills/sharpen/SKILL.md` (`reframe` / `in-your-own-words`) before building or drafting.
- **Complex Front Door (`poteto-mode`)**: Multi-file changes, new features/PRDs, product resets, architecture/foundations, unknown bugs, perf tuning, dynamic UI/visual parity, deep forensics, or overnight runs -> read `~/.claude/skills/poteto-mode/SKILL.md` + `~/.gemini/config/pstack-official/docs/harness/claude-code.md` + `~/.claude/rules/pstack-models.md`. Let `poteto-mode` choose playbooks - opening `~/.gemini/config/plugins/pstack/playbooks/product-prd/PLAYBOOK.md` ONLY for new/reset feature ideation or PRDs (Tier 1 Light / Tier 2 Standard / Tier 3 Full), never during pure coding/bugs/refactors.
- **Standalone Shortcuts**: `bro`, `unslop`, `ketchup`, `recall`, `correct` (>=2x bug), `interrogate`, `blast-radius` (under `~/.claude/skills/<name>/SKILL.md`).

## 2. Subagent / Worker Routing (Keep Craft Quality, Block Nesting)

- **Scoped Workers**: Skip top-level orchestration (`poteto-mode` playbooks, unsolicited `sharpen` interviews, nested `swarm`/`arena`, extra review rounds per `poteto-mode/worker.md`), UNLESS the brief delegates an independent sub-project. Activate matching craft skills (`~/.claude/skills/<name>/SKILL.md`) on demand:
  - Custom visual UI: `ui-director`, `optical-sdf-ui`, `protagonist-story-site`
  - TS/TSX: `typescript-best-practices`, `principle-type-system-discipline`
  - Bug/Refactor/State: `principle-fix-root-causes`, `principle-attack-the-premise`, `principle-laziness-protocol`, `principle-model-the-domain`, `principle-boundary-discipline`, `principle-subtract-before-you-add`, `principle-prove-it-works`
  - Tests/Blast/Comments/Concurrency: `tdd`, `principle-test-behavior-not-implementation`, `blast-radius`, `no-comments`, `principle-make-operations-idempotent`, `principle-separate-before-serializing-shared-state`, `statechart`
  - Perf: `benchmark-checklist`, `principle-explain-the-number`
  - Recon/Arch: `how`, `why`, `teach`, `architect`
  - PRDs/Specs/Docs/UX: `technical-writing`, `unslop`, `principle-experience-first`, `principle-redesign-from-first-principles`

## 3. Four Hard Anti-Infinite-Loop Circuit Breakers

1. **Max 2 Audit Rounds**: Round 1 = full scoped review; Round 2 = verify Round 1 fixes + new-diff P0 regressions ONLY (zero new unrelated edge cases). If unclosed after Round 2 -> STOP and escalate to the user.
2. **P0-Only Blocking**: Mark `FAIL` ONLY on crashes, silent data/math corruption, security/boundary breaches, or broken explicit acceptance criteria with runnable proof; style and speculative issues stay non-blocking `P1/P2`.
3. **No Reviewer Recursion**: Enforced by One-Way Reviewer Isolation above.
4. **CI Gate Bar**: Add a new CI/lint rule ONLY after >=2 real P0 recurrences AND explicit user approval.
