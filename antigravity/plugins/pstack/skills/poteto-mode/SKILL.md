---
name: poteto-mode
description: Official pstack master router for multi-file engineering, design, debugging, perf, and autonomous playbooks. Use for /poteto-mode or complex tasks.
---

# Official poteto-mode Entry

1. Read `~/.gemini/config/pstack-official/skills/poteto-mode/SKILL.md` in full (`read_file` caps at 800 lines / 45 KiB).
2. Apply `~/.gemini/config/pstack-adapters/antigravity.md` for Cursor -> Antigravity tool, path, and model mappings (`~/.gemini/config/pstack-models.md`).
3. Let `poteto-mode` choose its own playbook under `~/.gemini/config/pstack-official/skills/poteto-mode/playbooks/` and internal skills under `~/.gemini/config/pstack-official/skills/`.
4. **New-Feature / Product-Design Gate (Nested Playbook)**: Before entering `playbooks/feature.md` on a new feature, product reset, or PRD whose UX/mechanism is not yet locked, open `~/.gemini/config/plugins/pstack/playbooks/product-prd/PLAYBOOK.md` and pick **Tier 1 (Light)**, **Tier 2 (Standard)**, or **Tier 3 (Full)** to match scope. **Skip completely** for bug fixes, refactors, perf work, or already-specified coding tasks.
5. Enforce all 4 Anti-Infinite-Loop Circuit Breakers from `rules/pstack-router.md` (max 2 audit rounds, P0-only blocking with run-proof, one-way reviewer isolation, >=2 P0 recurrence bar for CI gates).
