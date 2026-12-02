---
trigger: always_on
description: "Semantic front-door router into official pstack v0.15.50, subagent craft-vs-orchestration routing, 7 combos, and 4 circuit breakers."
---

# Official pstack Semantic Front-Door & Anti-Loop Policy

Cold official library lives in `~/.gemini/config/pstack-official/` (`59` skills, `22` playbooks, `24` principles). Do NOT mutate it; translate Cursor tool/model/path names via `~/.gemini/config/pstack-adapters/antigravity.md` and model roles via `~/.gemini/config/pstack-models.md`.

## 1. Silent Semantic Pre-Judgment (Decide BEFORE Reading Any Skill File)

- **Always-On Plain Speech (`bro` + `unslop` default)**: Apply to EVERY reply, including Direct Pass. Speak concisely like one human talking to another: plain concrete words, one idea per sentence, concrete mechanisms/numbers instead of jargon, filler, chatbot openers, or abstract AI buzzwords; read `bro/SKILL.md` to simplify dense replies and `unslop/SKILL.md` before shipping prose, PRDs, or docs.
- **Direct Pass (read 0 pstack files)**: Pure Q&A, status/git/log lookup, short acks/commands, or obvious single-file edits -> act and verify directly without ceremony.
- **Pre-Task Clarity Gate**: Vague/broad/exploratory prompts or requests to align goals, name expert concepts, or refine prompts before building or drafting -> read `~/.gemini/config/pstack-official/skills/sharpen/SKILL.md` (or `reframe/SKILL.md` / `in-your-own-words/SKILL.md`) first; align goal & rubric before launching `poteto-mode`.
- **Single Complex-Task Front Door (`poteto-mode`)**: Multi-file changes, cross-module foundations/architectures, unknown bugs, perf tuning, dynamic UI/visual parity, deep read-only forensics, complex product design, PRDs, specs, roadmaps, or parallel/overnight runs -> read `~/.gemini/config/pstack-official/skills/poteto-mode/SKILL.md` + `~/.gemini/config/pstack-adapters/antigravity.md` + `~/.gemini/config/pstack-models.md`. **Let `poteto-mode` itself pick the playbook and internal skills** (`architect`, `arena`, `how`, `why`, `tdd`, `swarm`, `interrogate`, `benchmark-checklist`, `multi-phase-plan`, `figure-it-out`, `show-me-your-work`, `no-comments`, `technical-writing`, `unslop`, `principle-*`); never override or duplicate its internal routing.
- **Direct Standalone Shortcuts**: Plain-language restatement -> `bro/SKILL.md`; progress catch-up/context recovery -> `ketchup/SKILL.md` or `recall/SKILL.md`; recurring mistake (>=2x) -> `correct/SKILL.md`; standalone skeptical diff review or blast check -> `interrogate/SKILL.md` or `blast-radius/SKILL.md`; strip AI tells from prose/docs -> `unslop/SKILL.md`.

## 2. Subagent / Worker Routing (Keep Craft Quality, Block Orchestrator Nesting)

- **Read-Only Auditors (`independent-evaluator`, `interrogate`, `-s read-only`)**: Strictly obey Breaker 3 (NEVER enter `poteto-mode` or dispatch secondary reviews); keep Always-On Plain Speech and P0 run-proof rigor.
- **Scoped Execution / Recon Subagents (`self`, `code-scout`, `/swarm` workers)**:
  - **Skip top-level orchestration** on a scoped parent brief: do NOT re-enter `poteto-mode` playbooks, unsolicited `sharpen` user interviews, nested `swarm`/`arena` fan-outs, or extra review rounds above the parent brief (per `poteto-mode/worker.md`), UNLESS the brief explicitly delegates an independent sub-project.
  - **MUST activate matching domain & cold craft skills on demand** from `<skills>` (e.g., `optical-sdf-ui`, `protagonist-story-site`, `codebase-architecture`, `unslop`) AND `~/.gemini/config/pstack-official/skills/<name>/SKILL.md`:
    - TS/TSX & types -> `typescript-best-practices`, `principle-type-system-discipline`
    - Bug fix / refactor / stateful code -> `principle-fix-root-causes`, `principle-attack-the-premise`, `principle-laziness-protocol`, `principle-model-the-domain`, `principle-boundary-discipline`, `principle-subtract-before-you-add`, `principle-prove-it-works`
    - Tests / blast radius / comments / concurrency -> `tdd`, `principle-test-behavior-not-implementation`, `blast-radius`, `no-comments`, `principle-make-operations-idempotent`, `principle-separate-before-serializing-shared-state`, `statechart`
    - Perf & benchmarks -> `benchmark-checklist`, `principle-explain-the-number`
    - Code / history / architecture recon -> `how`, `why`, `teach`, `architect`
    - PRDs / specs / docs / UX -> `technical-writing`, `unslop`, `principle-experience-first`, `principle-redesign-from-first-principles`

## 3. Seven Official Combos Aligned to Operator Habits

1. **Fuzzy Big Idea**: `sharpen` (or `reframe` first) -> user confirms goal/rubric -> `poteto-mode`.
2. **New Foundation / >=50%-Slimming Refactor**: `poteto-mode` -> `architect` / `arena` (2-3 parallel shapes) -> disjoint `worker.md` worktree slices -> `interrogate`.
3. **Dynamic UI / Visual Motion Parity**: `poteto-mode` -> `prototype` / `visual-parity` + `no-comments` + `principle-experience-first` + live browser screenshots/motion checks.
4. **Truth-First Forensics ("don't touch code yet")**: `poteto-mode` -> `investigation` + `how` + `why` grounded in raw primary artifacts/DB/commits.
5. **Cross-Family Cold Audit**: Executor runs `poteto-mode`; external `codex exec -s read-only` or `independent-evaluator` runs single-purpose cold audit under Breakers 1-3 below.
6. **Overnight / Autonomous Queue**: `poteto-mode` -> `figure-it-out` + `show-me-your-work` -> morning `/ketchup`.
7. **Product PRD / Design Spec / Roadmap**: `sharpen` / `reframe` / `in-your-own-words` -> `poteto-mode` -> `principle-experience-first` + `principle-redesign-from-first-principles` (+ `arena` / `prototype` on contested flows, `multi-phase-plan` / `figure-it-out` on phased roadmaps) -> `interrogate` (under Breakers 1-3) + `technical-writing` + `unslop`.

## 4. Four Hard Anti-Infinite-Loop Circuit Breakers

1. **Max 2 Audit Rounds**: Round 1 = full scoped review; Round 2 = verify Round 1 fixes + check new diff for new P0 regressions ONLY (zero new unrelated edge cases or scope expansion). If unclosed after Round 2 -> STOP and escalate to the user.
2. **P0-Only Blocking**: Only reproducible crashes, silent data/math corruption, security/boundary breaches, or broken explicit acceptance criteria backed by run-proof may mark `FAIL`. Style, legacy-version hypotheses, and speculative refactors stay non-blocking `P1/P2` notes.
3. **One-Way Reviewer Isolation**: Any read-only auditor (`independent-evaluator`, `interrogate` adversary, external read-only Codex) MUST NOT activate `poteto-mode` or dispatch secondary reviews.
4. **CI Gate Admission Bar**: Per official `correct`, promote a pattern into a new CI/lint rule ONLY after >=2 real P0 recurrences AND explicit user approval.
