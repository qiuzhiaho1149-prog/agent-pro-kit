# Deep-Module & Vertical-Slice Architecture Rubric

Reference patterns and review checklist synthesized from John Ousterhout (*A Philosophy of Software Design*), Vertical Slice Architecture, and Functional Core / Imperative Shell—adapted for parallel multi-agent execution without mechanical line-count slicing.

## 1. Smell Diagnostic Matrix (Cohesion vs. Entanglement)

| Smell | Symptom in Agentic Workflows | Structural Remedy |
| :--- | :--- | :--- |
| **Entangled God File (mixing UI + SSE/HTTP + DB + domain policy)** | Unrelated feature changes collide in the same file; high parallel-agent merge conflicts and sprawling mutable state. | Decompose along **orthogonal responsibility axes** inside a **Vertical Slice Package** (e.g., declarative View + Session/I/O Controller + Pure Domain Core behind one package facade). |
| **Mechanical Slicing (`part1.ts` / `part2.ts` or chopping one solver/state machine)** | Forces constant cross-file jumping to trace a single invariant or equation; leaks internal intermediate state across files. | **Keep whole in one file** regardless of length. Never split a single cohesive engine, solver, contract catalog, or test suite to satisfy cosmetic size targets. |
| **Pass-Through Shallow Chain (`A -> B -> C -> D` forwarding identical args)** | Forces 4–6 file hops to verify one behavior; changing one field breaks signatures across scattered wrappers. | **Collapse** intermediate pass-through wrappers into one deep module. |
| **Horizontal Layer Scatter (`controllers/x`, `services/x`, `repos/x`, `dtos/x`)** | Every feature edit touches 5 distant directories, polluting context with unrelated sibling features. | Co-locate handler, domain core, storage adapter, and tests inside one vertical feature slice directory. |
| **Single-File Swarm Write-Lock Anti-Pattern** | Coordinator brief says `touch ONLY src/Feature.jsx`, forcing the worker to cram UI, streaming, and state into one monolith. | Scope Swarm write domains to a **feature directory glob** (`src/feature/**`) with an explicit public entry contract. |
| **Temporal / Split Concurrency State** | Callers must invoke `init()`, `prepare()`, then `run()` in secret order, or lock acquisition and release are split across files. | Encode lifecycle states in types (`Unvalidated -> Validated -> Settled`) and keep lock-ordering/transaction boundaries whole inside a single shell file. |

## 2. Language-Idiomatic Package Facade Mechanics (Preventing Circular Imports)

| Language | Public Facade Surface | Internal Module Encapsulation & Import Rule |
| :--- | :--- | :--- |
| **TypeScript / JS / ESM** | `<feature>/index.ts` or `index.mjs` (exports only public entrypoints & contract types) | Internal files (`core.ts`, `controller.ts`, `View.tsx`) import siblings directly (`./core`), **never** `./index` (avoids ESM/bundler initialization cycles). |
| **Python** | `<feature>/__init__.py` (pure `__all__` re-exports; zero runtime logic or I/O) | Prefix private modules with `_` (`_core.py`, `_shell.py`); internal modules use relative sibling imports (`from ._core import ...`), **never** `from <pkg> import ...`. |
| **Go** | `internal/<feature>/` package directory (exported `PascalCase` identifiers are the facade; **no `index.go`**) | Co-locate `<feature>.go` (public entrypoints + tx shell), `rules.go` (unexported pure functions), and `<feature>_test.go` inside the **same** package; compiler enforces `internal/` visibility without subpackage import cycles. |
| **Rust** | `src/<feature>.rs` + `src/<feature>/` (or `mod.rs`) | Declare internal submodules as private `mod core; mod shell;` and re-export only the narrow public contract via `pub use` / `pub(crate)`. |
| **Java / Kotlin** | Public Facade class/interface in `.../<feature>/` | Mark internal core/store/adapter classes package-private (Java default visibility) or `internal` (Kotlin module boundary). |

## 3. Orthogonal Responsibility Blueprints by Subsystem Archetype

### A. Interactive Client / Full-Stack Workspace Feature
- **Declarative View Component(s)**: Pure rendering and interaction bindings receiving typed state & callbacks.
- **Session / Stream / Command Controller**: Owns SSE/WebSocket lifecycles, optimistic updates, retries, and API dispatch.
- **Pure View-Model / Domain Selectors**: Deterministic state transitions, validation, diffing, and formatting (testable in Node/JVM without DOM/UI).

### B. Stateful Workflow / Transactional Backend Service
- **Public Facade / Entry**: Narrow command/query signatures and domain contract types.
- **Pure Functional Core**: Deterministic policy checks, DAG/graph planning, domain math, and state transitions `(State, Command) -> Result<(NextState, EffectIntent[]), DomainError>` with zero I/O.
- **Transactional / I/O Shell**: Owns DB transactions, idempotency keys, lock ordering, external provider calls, and `EffectIntent` execution in one cohesive module.

### C. Computational / Algorithmic / Protocol Engine
- **Pure Solver / Compiler / State Core**: Keep cohesive mathematical solvers, physics/geometry rigs, AST/IR compilers, or deterministic event/accounting engines **whole** per domain responsibility (using table-driven dispatch where appropriate; zero file/network I/O).
- **Isolated Data / Runtime I/O Shell**: Stream/dataset readers, binary/storage/API adapters, caching, and artifact writers.

## 4. Read-Only Architecture Survey Report Template

1. **Entanglement & Churn Inventory**: Multi-concern hotspots identified via `git log` churn + `codegraph impact` fan-in/fan-out (distinguishing entangled God files that need orthogonal separation from cohesive engines that should stay whole).
2. **Deepening / Orthogonal Slicing Proposals**:
   - Current callers & blast radius;
   - Proposed **Narrow Public Interface** (exact signatures);
   - Proposed orthogonal responsibility split (`UI` vs. `Controller` vs. `Functional Core` vs. `Imperative Shell`) passing both the **Deletion Test** and **Seam Test**;
   - Parallel Swarm ownership boundaries (`<feature>/**` directory globs) and characterization test seam.
