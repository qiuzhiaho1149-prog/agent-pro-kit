# Product Ideation & Feature Design (Nested `poteto-mode` Playbook)

Nested inside `poteto-mode`. **Skip completely** for bug fixes, refactors, perf work, or already-specified coding tasks — go straight to `playbooks/feature.md` or the matching engineering playbook.

## 1. Proportionality Ladder (Pick One Tier Before Acting)

Match ceremony to actual blast radius. Never use Tier 3 ceremony on a small UI tweak, and never skip Tier 3 rigor on an irreversible multi-system bet.

| Tier | When to Use | What to Run |
| :--- | :--- | :--- |
| **Tier 0 — Skip** | Exact spec already given, pure coding, bug fix, refactor, perf | Exit immediately to `poteto-mode` coding playbooks (`0` PRD ceremony). |
| **Tier 1 — Light** | Small / single-layer feature (e.g., frontend control, filter, modal, single endpoint) | Inline 1-block sanity check before coding: 1 premise/edge-case check + 1 subtractive or UX-lift idea + 3-bullet `Trigger -> Behavior -> Fallback` contract. Pause only if a choice is irreversible; otherwise proceed to code. Load **0** reference packs. |
| **Tier 2 — Standard** | Multi-screen / cross-layer feature or workflow redesign (e.g., Web/App + API/DB) | Lean Stage 0 (only if existing repo) -> concise Stage 1 pitch (Premise Attack, 1 Subtractive Move, 1–2 upgrades, 2–3 distinct mechanism options, 2–3 key forks) -> neutral Stage 2 PRD covering **only** touched layers. Stage 3 review optional. |
| **Tier 3 — Full** | High-stakes `0->1`, major `Reset`/`Rewrite`, or multi-domain system (hardware, AI agent/memory, distributed sync, new company takeover) | Full Stage 0–4 workflow + selective domain reference packs + optional Stage 1 `Arena` bakeoff + automatic bounded Stage 3 cold review. |

## 2. Precedence Override (Active Only During Tier 1–3 Discovery)

While discovering *what* to build (before design sign-off), **suspend** `poteto-mode`'s *Laziness Protocol* ("smallest change"), *Never Block on the Human*, *Just do it*, and `technical-writing`'s dry-doc/20-word caps. **Retain** `unslop`, `Experience First`, `Redesign from First Principles`, `Exhaust the Design Space`, and *"No is an acceptable answer"*. Once signed off, return immediately to normal `poteto-mode` coding discipline.

## 3. On-Demand Reference Packs (Load ONLY When Scope Touches That Domain)

| Trigger Condition | Load Once |
| :--- | :--- |
| Existing company, product, docs, or legacy codebase (Tier 2–3) | `references/brownfield-audit.md` |
| Physical hardware, sensors, radio, battery, offline sync, OTA | `references/hardware-cloud.md` |
| AI agent autonomy, tool permissions, multi-tier memory, evals | `references/agent-memory.md` |
| Tier 3 high-stakes `Arena` bakeoff, Stage 3 adversarial review, or Stage 4 retro | `references/review-and-retro.md` |

## 4. Universal Discipline (All Tiers)

- **Plain Speech ("说人话")**: Short clear Chinese sentences with concrete mechanisms and real units (`ms`, `KB`, `%`, cost, error rate). Ban hollow filler (`赋能`, `闭环`, `抓手`, `全链路`, `seamless`, `smart orchestration`).
- **Evidence & Math Discipline**: Never present an unverified legacy assumption as fact — mark system claims `[Verified]` (with file/schema/doc source) or `[Assumed — Verify First]`. Never cite a bare cost/saving/latency percentage without a 1-line arithmetic formula or `[Rough Estimate]`.

## 5. Stages (Run Only What the Selected Tier Requires)

### Stage 0: Brownfield Reality Anchor *(Tier 2–3 on existing systems only)*
Load `references/brownfield-audit.md`. Inspect primary reality first (code via CodeGraph/`how`/`why`, live schemas, docs, real constraints/bug scars). Log **Chesterton's Fence** for odd legacy rules and issue **`Extend`** vs **`Reset`** vs **`Rewrite`**. Pause at Gate 0 if unknowns block Stage 1.

### Stage 1: Divergent Product Co-Founder Pitch *(Tier 2–3; if user says `直接出稿`, put Premise Attack + Upgrades at top of PRD)*
1. **Premise Attack**: Expose the hidden causal claim (`"X drives Y because Z"`), test its weakest link, and name **2 Silent Killers** that fail in week 2.
2. **Creative Leaps**: 1 **Subtractive Move** (cut a step/knob removing half the failure surface while keeping ~80% value) + 1 **Asymmetric Wedge** (turn a constraint into an advantage) + 1–3 unasked **Complementary Upgrades** that sharpen the user loop.
3. **Mechanism Bets** *(NEVER S/M/L scope tiers)*: 2–3 options differentiated by mechanism — each gives *Core Mechanism*, *Explicit Sacrifice*, *Engineering Complexity Tax*, and a falsifiable *Kill Metric*. *(At Tier 3 high-stakes/contested bets, optionally run `Arena` per `references/review-and-retro.md` §1.)*
4. **Irreversible Forks**: Compact table (`Fork | Option A vs B | Trade-off | Recommended Call`). **STOP and let the user pick or remix.**

### Stage 2: Plain-Speech Cross-Role PRD Contract *(Tier 2–3, After Sign-Off)*
Write behaviors as `Trigger -> Actor -> Action -> Observable Output -> Failure Fallback`, covering **only the layers this feature touches**:
1. **Shared Glossary (`One Thing = One Name`) & Bet Card**: Table (`Term | User Meaning | System/Data Meaning`), Non-Goals, Kill Metric, load-bearing invariants.
2. **End-to-End Hero Flow & State Machine**: Walk only the touched layers (`UI / Client / API / DB / ...`) with concrete budgets.
3. **Affected Layer Boundaries**: Source-of-truth ownership, idempotency, failure handling, rate/cost caps, and migration per touched layer (pull in `hardware-cloud.md` or `agent-memory.md` ONLY when that domain is in scope).
4. **Degraded UX & Rollback Table**: `Failure Trigger | System Behavior | Exact User UI/Copy | Recovery Path`.
5. **Acceptance & Eval Gate**: Concrete verification criteria matched to touched layers (UI/API/data checks; add hardware HIL or AI longitudinal evals only when applicable) + **v1 Cutline & Open Risks**.

### Stage 3: Bounded Adversarial Review (`interrogate`) *(Tier 3 auto; Tier 2 optional)*
Load `references/review-and-retro.md` §2. Run 1 cold read-only reviewer (`independent-evaluator` or `codex exec -s read-only`) under Breakers 1–3 (Max 2 rounds, P0-only blocking, one-way isolation). Fix verified P0s and append the 3-line **Review Ledger**.

### Stage 4: Post-Review / Post-Launch Retro (`reflect`) *(On Feedback or Week-2 Outcomes)*
Load `references/review-and-retro.md` §3. Apply the 6-month durability filter: route project scars/rejected bets to `DEAD_ENDS.md` / `STATE.md`, and propose universal updates to `references/*.md` (wait for user approval; never bloat always-on rules).
