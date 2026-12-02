---
name: bootstrap-project
description: "Scaffolds an isolated project under ~/Documents/Antigravity/<name>/ with git init, GEMINI.md, STATE.md, DEAD_ENDS.md, hooks, and archetype rules. Use when starting a new project."
---

# Bootstrap Project Workspace

Use this skill whenever spinning up a new project so every workspace starts with clean isolation, zero global pollution, and high-signal context hygiene.

## Workflow

1. **Clarify Minimal Inputs & Run Blindspot Pass**:
   - Inspect `<workspace>` (if it already exists) and confirm only missing essentials:
     - Project slug (created under `~/Documents/Antigravity/<slug>/` unless another path is specified)
     - Structural archetype:
       - `exploratory-research` (strategy, architecture synthesis, domain/system teardowns)
       - `empirical-modeling` (data-intensive modeling, simulation, iterative hypothesis & benchmark loops)
       - `systems-engineering` (applications, services, libraries, or multi-repo/worktree systems)
     - Systemic North Star objective, falsifiable success criteria, and hard environmental constraints.
   - **Strict Sibling Isolation**: Derive all scaffolded files strictly from [project-templates.md](./references/project-templates.md) and the active workspace—**never** list `~/Documents/Antigravity/` or read sibling project directories for inspiration.

2. **Read Neutral Archetype Blueprints**:
   - Load [project-templates.md](./references/project-templates.md) and adapt the matching structural archetype to the user's domain without carrying over unrelated terminology.

3. **Scaffold & Initialize**:
   - Create `~/Documents/Antigravity/<slug>/` and immediately run `git init` so Antigravity's upward rule discovery stops cleanly at the repository root.
   - Write `<workspace>/GEMINI.md` (plain Markdown, no YAML frontmatter, `< 60–80` lines—recording only the systemic objective, non-obvious gotchas, open unknowns gate, and verification invariants; omit obvious codebase boilerplate). **Never** create both `GEMINI.md` and `AGENTS.md` at the same repository root (prevents double-loading in Antigravity).
   - Write `<workspace>/STATE.md` (`< 80` lines) and `<workspace>/DEAD_ENDS.md`.
   - Write `<workspace>/.agents/hooks.json` and `chmod +x <workspace>/.agents/scripts/*.sh`.
   - Write `<workspace>/.agents/rules/*.md` with valid YAML frontmatter (`trigger: model_decision` + `description`, or `trigger: glob` + `globs`).

4. **Verify Deterministically & Hand Off**:
   - Run `~/.local/bin/antigravity-hook-check -w ~/Documents/Antigravity` (or test `.agents/scripts/session-context.sh` directly) and confirm `PASS`.
   - Advise opening `~/Documents/Antigravity/<slug>/` via **Projects → `+` → Add Folder** in the Antigravity sidebar and recommend any appropriate **Project-Level Settings** overrides.
