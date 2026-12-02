---
trigger: glob
globs: "**/*.py, **/*.jl, **/*.ts, **/*.tsx, **/*.mts, **/*.cts, **/*.js, **/*.jsx, **/*.mjs, **/*.cjs, **/*.go, **/*.rs, **/*.java, **/*.kt, **/*.kts, **/*.swift, **/*.c, **/*.cpp, **/*.h, **/*.hpp, **/*.cs, **/*.vue, **/*.svelte"
description: "Orthogonal responsibility modularity, deep modules, and package-scoped parallel ownership for source code."
---

# Engineering & Parallel Modularity Contract

1. **Orthogonal Separation Over Line-Count Slicing**:
   - Never mechanically chop cohesive modules into `part1`/`part2` fragments or shallow pass-through `helper`/`wrapper`/`manager` shims to hit arbitrary line quotas. Keep single-invariant modules (state machines, math/geometry solvers, compiler/DAG passes, transaction coordinators, declarative catalogs, schemas, flat test suites) intact.
   - **Oversize Checkpoints**: Treat repo soft thresholds (e.g., `>1,000` lines) as a pre-write reflection gate—apply the Deletion Test to split genuine orthogonal seams, or document cohesion and record an audited waiver per repo contract.
   - Split only along seams passing the **Deletion Test** (removing the boundary leaks hidden state, I/O, or algorithmic complexity):
     - Separate **UI View Rendering** from **State/Stream/Session Controllers** and **Pure Domain/View-Model Logic**.
     - Separate **Pure Functional Core** (deterministic rules, math, validation, planning—zero DB/network/FS/clock I/O) from **Imperative I/O & Transaction Shell** (cohesive locks, retries, idempotency, transactions).
     - **Anti-Accretion**: Add distinct new capabilities to legacy monoliths as dedicated modules/packages wired via a narrow entrypoint rather than piling inline handlers onto the God file.
2. **Package-Scoped Parallel Ownership (`/plan` & `Swarm`)**:
   - Partition parallel author write-domains by vertical feature directory/package glob (e.g., `src/agent-composer/**`, `internal/billing/**`) with an explicit facade contract—never lock a multi-concern slice to one file.
   - Activate `codebase-architecture` when designing multi-module subsystems or untangling God files.
