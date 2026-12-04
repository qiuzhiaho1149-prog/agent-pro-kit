# Core Agent Harness (`core-harness`)

Domain-neutral meta-harness for Antigravity, paired with `~/.gemini/config/GEMINI.md` and deduped cleanly against the official `pstack` plugin (`~/.gemini/config/plugins/pstack/`).

## Architecture Separation
- **Global Layer (`~/.gemini/config/GEMINI.md` + `plugins/core-harness/` + `plugins/pstack/`)**:
  - 100% domain- and project-neutral across exploratory research, data/simulation modeling, and software/systems engineering.
  - `~/.gemini/config/GEMINI.md` is the **sole** top-level global constitution (`Why -> Boundaries -> Construction Map -> How`, 3-tier model ladder, Attack-the-Premise 2-fail fuse, and structure-over-prose enforcement).
  - `core-harness` owns the Antigravity-native meta-harness components without duplicating `pstack`:
    - `rules/code-modularity.md` (`trigger: glob` on source files—0 tokens in non-code conversations) enforcing **Orthogonal Responsibility Separation**, **Anti-Accretion**, **Package-Scoped Swarm Write Domains**, and **Zero Mechanical Line-Count Slicing**.
    - Zero hooks: relies on Antigravity's native uninterrupted auto-compaction so long runs never receive main-thread `/compact` reminder noise.
    - `agents/independent-evaluator.md` (run-proof blind reviewer with `run_command` and anti-appeasement `[fix]`/`[dismiss]`/`[ask]` triage) and five non-overlapping meta-skills: `bootstrap-project`, `codebase-architecture`, `frame-ambition`, `adversarial-audit`, and `dream-consolidate`.
  - Official `pstack` (`~/.gemini/config/plugins/pstack/` + `~/.gemini/config/pstack-models.md`) is the sole workflow entry point, owning `poteto-mode`, `poteto-mode/worker.md`, `arena` (superseding the earlier `design-arena` port), `architect`, `correct`, `interrogate`, `show-me-your-work`, verification/formal-verification generators, and `.agents/playbooks/`.
- **Project Layer (`~/Documents/Antigravity/<slug>/`)**:
  - Initialized per workspace via `bootstrap-project` with `git init` at the root.
  - Holds project-scoped `GEMINI.md` (non-obvious gotchas, systemic objective, verifiers), `.agents/rules/`, `.agents/playbooks/`, `.agents/hooks.json`, `STATE.md`, and `DEAD_ENDS.md`.
