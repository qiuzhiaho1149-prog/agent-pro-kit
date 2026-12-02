---
name: adversarial-audit
description: "Delegates a cold, evidence-grounded blind review of deliverables, architectures, strategies, or code to read-only independent-evaluator against primary artifacts, rubrics, and DEAD_ENDS.md. Use before major milestones."
---

# Evidence-Grounded Adversarial Audit

Never self-grade substantive work in the authoring context. Run an isolated, evidence-based evaluation pass:

1. **Assemble Target & Primary Rubric**:
   - Identify exact deliverable file paths, diff/scope boundaries, and verification outputs to audit.
   - Locate `<workspace>/GEMINI.md` (or `AGENTS.md`), `<workspace>/DEAD_ENDS.md`, and matching rubrics in `<workspace>/.agents/rules/`.

2. **Invoke Isolated Read-Only Evaluator**:
   - Call `invoke_subagent` with `TypeName: "independent-evaluator"` (in active `/swarm` sessions, pick a **different frontier model family** from the implementer), passing **only**:
     - Deliverable paths and test/benchmark artifacts,
     - Project rubric / `GEMINI.md` / `DEAD_ENDS.md` paths,
     - High-consequence failure mechanics to probe.
   - Require run-proof (exact repro command + observed vs. expected output) and anti-appeasement `[fix]` / `[dismiss]` / `[ask]` triage for every finding or external review claim (zero rationalizations, zero finding-inflation).

3. **Phase-F Independent Re-Verification & Persistence**:
   - Re-run each reported `[fix]` repro command yourself. Merge duplicate root causes, fix verified `[fix]` defects before sign-off, record concrete disproofs for `[dismiss]` claims, and escalate `[ask]` items with clear options.
   - If the workspace has `audits/`, archive the audit summary and resolution in `audits/YYYY-MM-DD-<topic>.md` cleanly.
