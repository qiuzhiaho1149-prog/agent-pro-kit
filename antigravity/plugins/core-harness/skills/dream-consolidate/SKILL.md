---
name: dream-consolidate
description: "Consolidates project memory—promotes verified insights, logs falsified hypotheses into DEAD_ENDS.md, prunes scratch noise, and compresses STATE.md (<80 lines). Use between milestones or before /compact."
---

# Dream Consolidate (Attention & Memory Hygiene)

Run this procedure at milestone boundaries or when working notes accumulate attention-diluting noise:

1. **Verify Workspace Eligibility**:
   - Confirm the active workspace explicitly uses `STATE.md` / `DEAD_ENDS.md`. Never create these files in unrelated or external repositories.

2. **High-Signal Triage**:
   - **Promote Verified Knowledge & Gotchas**: Move validated findings, architectural decisions, and non-obvious gotchas from `notes/` into canonical docs (`architecture/`, `docs/`, or the workspace's existing charter—`GEMINI.md` by default, or `AGENTS.md` only if a legacy repo already uses it; never create a duplicate charter file), citing primary sources or experiment IDs. Omit obvious codebase boilerplate.
   - **Record Negative Results Permanently**: Append every falsified hypothesis, rejected design, or failed parameter regime to `DEAD_ENDS.md` with *what was tried*, *concrete evidence & failure mechanism*, and *what condition would be required to revisit it*. **Never delete valid entries from `DEAD_ENDS.md`.**
   - **Externalize Mechanical Guardrails**: When recurring mistakes are mechanical (e.g., unsafe commands, leaked paths), enforce them deterministically via `.agents/hooks.json` (verified with `~/.local/bin/antigravity-hook-check`) rather than piling defensive prose into `GEMINI.md`—while keeping ground-truth verifiers untouched.
   - **Prune Attention-Diluting Noise**: Archive or remove superseded scratch drafts in `notes/` whose conclusions have been promoted or falsified.
   - **Compress `STATE.md` (`< 80` lines)**: Rewrite `STATE.md` for sub-second next-session handoff:
     - Active milestone & systemic objective
     - Verified baseline (clickable links to canonical artifacts)
     - Open unknowns / next concrete actions

3. **Continue Uninterrupted**:
   - Once disk state is clean and verified, continue executing uninterrupted through native auto-compaction; only mention manual `/compact` or a fresh session if the user explicitly asks to reset context.
