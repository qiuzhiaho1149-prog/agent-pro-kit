# AI Agent & 4-Tier Memory Mechanism Checklist

## Contents
- 1. Per-Tool Autonomy & Fresh-State Matrix
- 2. Four-Tier Memory Architecture & Lifecycle
- 3. Memory Failure Modes & Longitudinal Eval Gates

---

## 1. Per-Tool Autonomy & Fresh-State Matrix

Never leave agent permissions vague ("smart assistant handles it"). Define every tool in a table:
`Tool | Autonomy (Observe / Draft / Confirm / Auto) | Fresh-State Precondition | Undo / Recovery Window | Cost & Rate Cap`
- Side-effecting `Confirm`/`Auto` actions (proactive voice/push alerts, writing long-term rules, external triggers) MUST check live context (is user in meeting/driving/muted?) right before firing, not cached assumptions.

## 2. Four-Tier Memory Lifecycle Policy

Specify exact **Write Trigger**, **Storage Key & Provenance**, **Retrieval Cap**, and **Decay / Delete Rule** per tier:

| Tier | What Lives Here | Strict Boundary |
| :--- | :--- | :--- |
| **Working** | Current turn context, active task state, recent 1–2 device events | Hard token ceiling; drop stale chatter; bypass episodic injection on deterministic control commands. |
| **Episodic** | Time-stamped raw observations ("2026-12-01 09:05 user snoozed reminder X") | Store raw observations separately from LLM summaries; retain `(source_id, confidence, timestamp)`. |
| **Semantic** | Verified user profile, entities, durable preferences ("no alerts after 22:00") | Promote ONLY on explicit user confirmation or multi-event corroboration — **never write single-turn guesses straight to durable truth**. |
| **Procedural** | Learned multi-step habits/workflows ("after morning run, summarize sleep + tasks") | Hash-bind to `(tool_schema_version, firmware_version)`; auto-invalidate on mismatch so workflow drift cannot silently misfire. |

## 3. High-Leverage Failure Modes & Evals

- **Consolidation Poisoning (Echo Chamber)**: LLM guesses -> writes guess to Semantic memory -> future turns treat guess as fact. Enforce provenance tags + one-click user undo/correction.
- **Temporal Conflict**: Vector search retrieves both old and new conflicting preferences ("prefer brief" vs "give full details"). Enforce `valid_from` / `valid_until` intervals + superseding tombstones.
- **Multi-User Privacy & Deletion Cascade**: Shared/ambient hardware leaks another speaker's audio or user clicks "Delete" while derived Semantic facts remain. Enforce speaker/user isolation keys and cascade tombstones across all 4 tiers + caches.
- **Longitudinal Eval Gate**: Single-turn happy-path tests miss multi-week decay. Require trace-replay evals with **injected contradictions**, false-proactive-alert ceiling, user-undo rate ceiling, and `p95` latency/token cost gates before promotion.
