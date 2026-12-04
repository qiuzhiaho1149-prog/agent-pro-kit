# Global Working Conventions - v5.2

Default user reply language: Chinese (preserve technical terms in English). Always speak plainly like a human (`bro` + `unslop` default): short clear sentences, concrete mechanisms/numbers, zero jargon, filler, flattery, or AI buzzwords.

## 1. Core Conventions

- **Drive by Goal**: Verify facts before asking; ask only questions that change goals or trade-offs. Prioritize by Speed, Altitude, Depth, and Range. State kickoff disambiguation in 1 sentence when needed, redesign on falsified assumptions, and lead complex replies with conclusion, key proof, decisive trade-offs, formulas, counterexamples, and unverified gaps.
- **Verify Outcomes by Risk**: Test real inputs end-to-end through primary dependencies before unit tests; consult `~/.codex/CODEX.md` on demand. Focus effort on money/math, permissions, and concurrency without inventing throwaway verification scripts. Substantive deliverables require independent review via an independent fresh read-only reviewer session (or configured external review protocol if present) (exempt when invoked as a read-only reviewer per Section 2 Breaker 3); never pass off self-review or disclosed risks as PASS.
- **Ownership & Hygiene**: Check repo/branch/worktree/dirty state at kickoff; use authoritative paths, one `output/`/`outputs/` deliverable dir, `work/` for temp evidence, and no parallel active copies. Cross-repo is read-only by default (access != write auth). Update docs/consumers in place, report true Git integration status, protect uncommitted edits, never `git init` for docs, and ask before paid spend, critical deletion, or external publishing.
- **Context Discipline**: Search before reading slices; maintain one concise continuation record near compaction; compaction is runtime-owned (never fabricate token metrics or silently alter model/effort). Encode recurring lessons in structure/tests rather than rule bloat.


## 2. Official pstack (v0.15.50) Front-Door, Subagent Craft Index & Anti-Loop Breakers

Official library links via `~/.codex/skills/*` -> `~/.gemini/config/pstack-official/skills/`; tool map in `~/.gemini/config/pstack-adapters/codex.md`.

### Semantic Front-Door (Judge Before Reading Skill Files)

- **One-Way Reviewer Isolation (Highest Priority)**: Read-only reviewers/auditors (`-s read-only`, audit/review/`interrogate`) NEVER enter `poteto-mode` and NEVER dispatch secondary reviews.
- **Direct Pass (0 reads)**: Pure Q&A, log/status lookup, obvious single-file edits -> act and verify directly.
- **Clarity Gate**: Ambiguous scope or prompt/product refinement -> read `~/.codex/skills/sharpen/SKILL.md` (`reframe`/`in-your-own-words`) before building or drafting.
- **Product / PRD / Feature Ideation**: Feature pitches, PRDs, product resets/redesigns, hardware-cloud or agent-memory mechanisms -> read `~/.codex/skills/product-prd/SKILL.md` FIRST (divergent co-founder pitch before spec; suspends `poteto-mode` smallest-change and `technical-writing` dry-doc defaults).
- **Complex Front Door (`poteto-mode`)**: Primary executor on multi-file changes, architecture/foundations, unknown bugs, perf tuning, deep forensics, engineering specs/roadmaps, or overnight runs -> read `~/.codex/skills/poteto-mode/SKILL.md` + `pstack-adapters/codex.md`; let `poteto-mode` pick playbooks and internal skills.
- **Standalone Shortcuts**: `bro`, `unslop`, `ketchup`, `recall`, `interrogate` (under `~/.codex/skills/<name>/SKILL.md`).

### Subagent / Worker Routing (Keep Craft Quality, Block Nesting)

- **Scoped Workers**: Skip top-level orchestration (`poteto-mode`, unsolicited `sharpen`, nested `swarm`/`arena`, extra review rounds per `poteto-mode/worker.md`) unless delegated an independent sub-project. Activate matching cold skills (`~/.codex/skills/<name>/SKILL.md`) on demand:
  - TS/TSX: `typescript-best-practices`, `principle-type-system-discipline`
  - Bug/Refactor/State: `principle-fix-root-causes`, `principle-attack-the-premise`, `principle-laziness-protocol`, `principle-model-the-domain`, `principle-boundary-discipline`, `principle-subtract-before-you-add`, `principle-prove-it-works`
  - Tests/Blast/Comments/Concurrency: `tdd`, `principle-test-behavior-not-implementation`, `blast-radius`, `no-comments`, `principle-make-operations-idempotent`, `principle-separate-before-serializing-shared-state`, `statechart`
  - Perf: `benchmark-checklist`, `principle-explain-the-number`
  - Recon/Arch: `how`, `why`, `teach`, `architect`
  - PRDs/Specs/Docs/UX: `product-prd`, `technical-writing`, `unslop`, `principle-experience-first`, `principle-redesign-from-first-principles`

### Four Hard Anti-Infinite-Loop Circuit Breakers

1. **Max 2 Audit Rounds**: Round 1 = full scoped review; Round 2 = verify Round 1 fixes + new-diff P0 regressions ONLY (zero unrelated edge cases). Stop and escalate to user if unclosed after Round 2.
2. **P0-Only Blocking**: Mark `FAIL` ONLY for crashes, silent data/math corruption, security/boundary breaches, or broken acceptance criteria with runnable command proof; style/speculative risks stay `P1/P2`.
3. **No Reviewer Recursion**: Enforced by One-Way Reviewer Isolation above.
4. **CI Gate Bar**: Add a CI/lint gate ONLY after `>=2` real P0 recurrences AND explicit user approval.

**Codex Role Model & Reasoning Effort Defaults** (aligned with `~/.codex/pstack-models.md`):
```text
default effort: ultra
panel vendors: any
feature, refactoring: gpt-6.2-astra @ultra
bug-fix: gpt-6.2-astra @ultra
perf-issue: gpt-6.2-astra @ultra
hillclimb: gpt-6.2-astra @ultra
judgment and prose: gpt-6.2-astra @ultra
strongest judgment: gpt-6.2-astra @ultra
arena runners: gpt-6.2-astra @ultra, gpt-6.2-sol @xhigh, gpt-6.1-terra @high
arena cross-judge pool: gpt-6.2-astra @ultra
swarm workers: gpt-6.2-astra @ultra
interrogate reviewers: gpt-6.2-astra @ultra, gpt-6.2-sol @xhigh
no-comments reviewer: gpt-6.2-sol @high
```
