---
trigger: always_on
description: "Lean semantic front-door into official pstack v0.15.50, subagent craft index, and 4 anti-loop circuit breakers."
---

# pstack Front-Door & Anti-Loop Policy

Cold official library: `~/.gemini/config/pstack-official/` (`59` skills, `22` playbooks, `24` principles). Do NOT mutate it; translate Cursor names via `~/.gemini/config/pstack-adapters/antigravity.md` and `~/.gemini/config/pstack-models.md`.

## 1. Semantic Pre-Judgment (Decide Before Reading Any Skill)

- **Plain Speech Default (`bro` + `unslop`)**: Apply to EVERY reply, including Direct Pass: plain human language, one idea per sentence, concrete mechanisms/numbers, zero filler or AI buzzwords; use `bro/SKILL.md` to simplify dense text and `unslop/SKILL.md` before shipping docs/PRDs.
- **Direct Pass (0 reads)**: Q&A, status/git/log lookup, or obvious single-file edits -> act and verify directly.
- **Clarity Gate**: Ambiguous/broad goals or prompt/scope refinement -> read `pstack-official/skills/sharpen/SKILL.md` (or `reframe` / `in-your-own-words`) before building or drafting.
- **Product / PRD / Feature Ideation**: Feature pitches, PRDs, product resets/redesigns, hardware-cloud or agent-memory mechanisms -> read `~/.gemini/config/skills/product-prd/SKILL.md` FIRST (divergent co-founder pitch before spec; suspends `poteto-mode` smallest-change and `technical-writing` dry-doc defaults).
- **Complex Front Door (`poteto-mode`)**: Multi-file changes, architecture/foundations, unknown bugs, perf tuning, dynamic UI/visual parity, deep forensics, engineering specs/roadmaps, or overnight runs -> read `pstack-official/skills/poteto-mode/SKILL.md` + `pstack-adapters/antigravity.md` + `pstack-models.md`. Let `poteto-mode` choose playbooks and internal skills.
- **Standalone Shortcuts**: `bro`, `unslop`, `ketchup`, `recall`, `correct` (>=2x bug), `interrogate`, `blast-radius`.

## 2. Subagent / Worker Routing (Keep Craft Quality, Block Nesting)

- **Read-Only Auditors (`independent-evaluator`, `interrogate`, `-s read-only`)**: Strictly obey Breaker 3; keep Plain Speech and P0 run-proof rigor.
- **Scoped Execution / Recon Subagents (`self`, `code-scout`, `/swarm` workers)**:
  - Skip top-level orchestration (`poteto-mode` playbooks, unsolicited `sharpen` interviews, nested `swarm`/`arena`, extra review rounds per `poteto-mode/worker.md`), UNLESS the brief delegates an independent sub-project.
  - Activate matching `<skills>` (`optical-sdf-ui`, `protagonist-story-site`, `codebase-architecture`, `unslop`) AND cold skills (`~/.gemini/config/pstack-official/skills/<name>/SKILL.md`) on demand:
    - TS/TSX: `typescript-best-practices`, `principle-type-system-discipline`
    - Bug/Refactor/State: `principle-fix-root-causes`, `principle-attack-the-premise`, `principle-laziness-protocol`, `principle-model-the-domain`, `principle-boundary-discipline`, `principle-subtract-before-you-add`, `principle-prove-it-works`
    - Tests/Blast/Comments/Concurrency: `tdd`, `principle-test-behavior-not-implementation`, `blast-radius`, `no-comments`, `principle-make-operations-idempotent`, `principle-separate-before-serializing-shared-state`, `statechart`
    - Perf: `benchmark-checklist`, `principle-explain-the-number`
    - Recon/Arch: `how`, `why`, `teach`, `architect`
    - PRDs/Specs/Docs/UX: `product-prd`, `technical-writing`, `unslop`, `principle-experience-first`, `principle-redesign-from-first-principles`

## 3. Four Hard Anti-Infinite-Loop Circuit Breakers

1. **Max 2 Audit Rounds**: Round 1 = full scoped review; Round 2 = verify Round 1 fixes + new-diff P0 regressions ONLY (zero new unrelated edge cases). If unclosed after Round 2 -> STOP and escalate to the user.
2. **P0-Only Blocking**: Mark `FAIL` ONLY on crashes, silent data/math corruption, security/boundary breaches, or broken explicit acceptance criteria with runnable proof; style and speculative issues stay non-blocking `P1/P2`.
3. **One-Way Reviewer Isolation**: Read-only auditors MUST NOT activate `poteto-mode` or dispatch secondary reviews.
4. **CI Gate Bar**: Add a new CI/lint rule ONLY after >=2 real P0 recurrences AND explicit user approval.
