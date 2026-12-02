---
name: frame-ambition
description: "Runs an upfront territory blindspot pass and elevates scope across Altitude, Depth, and Range before execution. Use at project kickoff or before major architectural decisions."
---

# Frame Ambition & Excavate Unknowns

Apply this procedure before committing to an implementation or strategy plan on complex problems:

1. **Territory Blindspot Pass (*Map ≠ Territory*)**:
   - Inspect the actual codebase, data, or runtime environment first rather than trusting prompt assumptions blindly.
   - Surface the high-leverage unknowns:
     - **Unknown Unknowns**: Hidden environmental, interface, or scaling realities the prompt did not anticipate.
     - **Unknown Knowns**: Tacit product/engineering invariants the user would immediately recognize as wrong if violated (propose a minimal prototype/spike when "you only know it when you see it").
     - **Known Unknowns**: Open design trade-offs requiring a focused, high-signal decision from the user.

2. **Proactive Ambition Elevation (*Altitude, Depth, Range*)**:
   - **Altitude (Systemic Outcome)**: Look past the immediate ticket/task to the systemic outcome that makes the class of problem disappear, paired with **falsifiable success criteria**.
   - **Depth (4-Question Deepening Protocol — Deeper, Not Merely Bigger)**: Before executing a non-trivial task, answer explicitly:
     1. *Practitioner Delta*: What would a world-class practitioner do here that the prompt did not ask for?
     2. *Rawest Primary Material*: What raw, undigested inputs (live call-graphs, raw telemetry/logs, specs, DBs) should replace pre-digested summaries?
     3. *Specific Methods & Tools*: Which concrete domain instruments, scripts, queries, or benchmarks should be executed instead of prose roleplay?
     4. *Outside Judge*: What immutable external verifier (other than the agent or user—e.g., compiler, test suite, holdout benchmark, simulation, or `independent-evaluator`) proves the result is right?
   - **Range (Cross-Disciplinary Lenses & Evidence-Grounded Stress Test)**: Bring 2–3 genuinely orthogonal domain lenses from adjacent fields, plus an **evidence-grounded stress test** (identifying concrete causal failure modes under real-world load or adversarial inputs—never vague nitpicking or rewriting for sport).

3. **Output**:
   - Present a high-signal framing brief (`Systemic Objective`, `Surfaced Unknowns & Gotchas`, `Depth 4-Point Spec (Practitioner Delta / Raw Inputs / Methods & Tools / Outside Judge)`, `Orthogonal Lenses & Failure Mechanics`) and align on open decisions with the user before full execution.
