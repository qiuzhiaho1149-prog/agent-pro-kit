# Arena Bakeoff, Bounded Adversarial Review & Post-Review Retro

## Contents
- 1. Optional Multi-Agent `Arena` Bakeoff (Stage 1 — High-Stakes Only)
- 2. Stage 3 — Bounded Cross-Role Adversarial Review (`interrogate`)
- 3. Stage 4 — Post-Review / Post-Launch Retrospective (`reflect`)

---

## 1. Optional Multi-Agent `Arena` Bakeoff (Stage 1)

Use ONLY for high-lock-in `0 -> 1` directions, contested `Reset`/`Rewrite` bets, or when the user asks for `arena` / 赛马. Skip on routine additive features.

1. **Frame**: Lock the shared Stage 0 Reality Anchor plus 3–5 gradeable criteria (core loop leverage, engineering/cost feasibility, failure/safety boundaries, 14-day falsifiability). Candidates receive only the shared grounding and task — never each other's output.
2. **Fan Out (2–3 Isolated Subagents)**: Spawn parallel fresh subagents (`self`, or mix with `codex exec -s read-only` when a second model family adds judgment diversity) assigned 3 orthogonal product lenses:
   - **Lens A — Extreme User Delight**: Maximize zero-friction Aha moment and trust recovery first; do not self-censor for engineering comfort.
   - **Lens B — Cost / Complexity Minimalist**: Cut state surface, infra/ops cost, latency, or BOM by `>=50%` while preserving core user value.
   - **Lens C — Paradigm Shift / Radical Simplification**: Question whether the workflow should invert (e.g., automation, ambient/AI execution, or zero-config UX instead of manual controls).
3. **Cross-Judge & Pick Base**: Score candidates criterion-by-criterion (optionally using 1 cold read-only judge) and pick the base with the cleanest mental model and sharpest engineering boundary.
4. **Graft (Never Average)**: Hand-fold 1–2 winning mechanisms from losing lenses into the chosen base so one coherent design survives. If candidates converge on one shape, ship consensus; if they diverge wildly, Stage 0 grounding was under-specified — re-ground instead of averaging.

## 2. Stage 3 — Bounded Cross-Role Adversarial Review (`interrogate`)

Run automatically on **Tier 3** PRDs (optional on Tier 2) before final Stage 2 delivery. Skip on Tier 1 or when the user asks for a fast draft (`快稿` / `跳过评审`).

### Hard Circuit Breakers (Non-Negotiable)
- **Breaker 1 (Max 2 Rounds)**: Round 1 = full scoped review of Stage 2 PRD; Round 2 = verify Round 1 P0 fixes + new-diff P0 regressions ONLY (zero new unrelated edge cases). If unclosed after Round 2, STOP and escalate to the user.
- **Breaker 2 (P0-Only Blocking)**: Revise/block ONLY on evidence-backed P0 defects (below). Style, wording taste, and speculative future risks stay non-blocking `P1/P2` or are dropped.
- **Breaker 3 (One-Way Reviewer Isolation)**: Run 1 cold read-only reviewer (`independent-evaluator` or `codex exec -s read-only`). The reviewer MUST NOT activate `poteto-mode` or dispatch secondary reviews.

### Two Mandatory Adversarial Lenses (Single Cold Reviewer Brief)
1. **Engineering / Domain Skeptic**: Flag only provable defects — (a) unverified assumptions phrased as confirmed facts (missing `[Assumed — Verify First]`), (b) bare cost/saving/latency percentages lacking a 1-line arithmetic formula or `[Rough Estimate]`, (c) broken end-to-end state transitions, missing ownership/idempotency/degraded fallback across *whichever layers are touched* (check `hardware-cloud.md` or `agent-memory.md` failure modes **only when those domains are in scope**).
2. **Skeptical Boss / End User**: Flag only concrete holes — (a) weak causal premise or un-falsifiable Kill Metric, (b) bloated v1 cutline, (c) cross-role glossary mismatch, (d) AI slop (`赋能`, `闭环`, `抓手`, `全链路`).

### Output & Closure
Every surviving P0 must cite the exact PRD section plus the concrete contradiction or missing mechanism. Fix verified P0s in the Stage 2 PRD and close with a 3-line **Review Ledger**: `Rounds run | P0 fixed (brief list) | Non-blocking P1/P2 or dropped count`.

## 3. Stage 4 — Post-Review / Post-Launch Retrospective (`reflect`)

Trigger when the user brings back stakeholder pushback, engineering vetoes, or post-launch week-2 outcomes.

1. **6-Month Durability Filter**: Keep a learning ONLY if it will still hold in 6 months and would change how a future PRD is designed. Drop one-offs, ticket numbers, and drifting metrics.
2. **Two-Bucket Routing**:
   - **Project Memory (`DEAD_ENDS.md` + `STATE.md`)**: Falsified product hypotheses, rejected bets (with concrete reasons), real engineering/domain/user scars, and decisive boss/user trade-offs.
   - **Playbook Evolution (`plugins/pstack/playbooks/product-prd/references/*.md`)**: Universal cross-project failure patterns that should fire on future products. Present `Accepted (problem, proposal, destination)`, `Rejected (reason)`, and `Automatable Backlog` (checks better enforced by evals/lints than prose), and **wait for user approval** before editing global files. Never bloat always-on rules (`GEMINI.md`, `AGENTS.md`, `pstack-router.md`).
