---
name: codebase-architecture
description: "Designs modular architectures and diagnoses God files vs. shallow sprawl using Deep Modules, Orthogonal Separation, Vertical Facades, Functional Core/Imperative Shell, and the Deletion Test. Activate when planning subsystems, refactoring monoliths, or partitioning Swarm write domains."
---

# Agent-Friendly Codebase Architecture & Deep-Module Design

Design modules that maximize **cohesion, AI context locality, and parallel multi-agent safety** while strictly rejecting both **Entangled God Files** (mixing UI, network/DB I/O, session orchestration, and domain policy in one file) and **Mechanical Line-Count Slicing** (chopping a cohesive engine into `part1`/`part2` or shallow pass-through wrappers).

Read [patterns-and-rubric.md](./references/patterns-and-rubric.md) for language-specific package facade conventions (TypeScript/ESM, Python, Go, Rust, Java/Kotlin), archetype blueprints, and diagnostic report templates.

## 1. Core Principles: Cohesion Over Arbitrary Line Quotas

- **Module (Scale-Agnostic)**: Any unit with an explicit **Interface** (types, invariants, error/concurrency contracts) and a hidden **Implementation** — a function, a single cohesive file, or a **vertical feature package directory**.
- **Deep Module**: Hides substantial domain rules, mathematical solvers, protocol details, or state transitions behind a narrow, simple interface (`Interface Complexity << Implementation Complexity`).
- **Shallow Module (Anti-Pattern)**: Exposes an interface nearly as complex as its body (e.g., pass-through `helper`/`wrapper`/`manager` shims forwarding the same parameters across files).
- **Zero Mechanical Slicing Invariant (With Audited Oversize Checkpoints)**:
  - **Never** mechanically chop a cohesive module into `part1`/`part2` fragments or pass-through shims solely to satisfy an arbitrary line quota.
  - Any module governed by **one cohesive responsibility or invariant**—such as a complex state machine, geometric/mathematical solver, compiler/DAG pass, concurrency/transaction coordinator, declarative contract/preset catalog, generated schema, or flat independent test suite—stays intact. When a repository enforces a soft oversize review threshold (e.g. `>1,000` lines), pause before crossing it to run the Deletion Test: split along orthogonal seams if unrelated concerns are entangled, or document cohesion and obtain an audited waiver per the repository's contract.

## 2. When and How to Decompose: Orthogonal Responsibility Seams

Decompose into separate modules inside a **Vertical Slice Package** **only** when distinct, independently changing responsibilities are entangled:

1. **UI View vs. Controller/Stream State vs. Pure Domain Logic**:
   - Keep declarative view components separate from SSE/WebSocket/network session controllers and pure state selectors/validators—never cram an entire multi-panel workspace, network streaming state machine, and data normalizers into one UI file.
2. **Functional Core vs. Imperative I/O Shell**:
   - **Functional Core**: Pure deterministic domain rules, pricing/risk math, graph compilation, validation, and state transitions (`(State, Input) -> Result<(NextState, EffectIntent[]), Error>` — zero DB/network/FS/clock I/O).
   - **Imperative Shell**: Thin in *domain policy decisions*, while keeping DB transactions, idempotency keys, retries, and lock-ordering invariants **whole in one shell file** so concurrency reasoning is never fragmented across files.
3. **Anti-Accretion on Existing Monoliths**:
   - When adding a distinct new capability (e.g., a new subsystem, tool family, or exhibition/mode controller) to an already crowded multi-responsibility file, implement the capability in its own dedicated module/package and wire it through a narrow entrypoint rather than appending hundreds of inline branches onto the monolith.
4. **Package-as-a-Deep-Module (Language-Idiomatic Facade)**:
   - Expose one narrow public contract for the capability while keeping internal implementation modules private to the package:
     - **TypeScript/JS**: `<feature>/index.ts` (or `index.mjs`) public facade; internal files import siblings directly (`./core`), **never** back through `./index`.
     - **Python**: `<feature>/__init__.py` pure re-exports (`__all__`, zero logic/side effects); private `_core.py` / `_shell.py` use relative sibling imports (`from ._core import ...`), **never** `from <pkg> import ...`.
     - **Go**: `internal/<feature>/` directory *is* the facade (exported `PascalCase` identifiers vs. package-private `camelCase` across `<feature>.go`, `rules.go`, `store.go`, `*_test.go` in the **same** Go package — no `index.go`, no cyclic subpackages).
     - **Rust**: `src/<feature>.rs` (or `mod.rs`) with private `mod` submodules and selective `pub use` / `pub(crate)`.
     - **Kotlin/Java**: Package/module boundary with `internal` or package-private implementation classes behind a narrow public port/controller.

## 3. Mandatory Gates Before Creating Any File

Before extracting a new file, verify **both** gates:
1. **Deletion Test**: *If we deleted this file boundary and merged it back, would callers become exposed to hidden state, I/O, or orthogonal domain complexity—or were we merely forwarding parameters / mechanically slicing one cohesive algorithm?* If the latter, **do not split**.
2. **Seam Test**: Can the extracted unit be verified through plain inputs and outputs without mocking internal sibling helpers?

## 4. Parallel Multi-Agent (`Swarm` / `/plan`) Partitioning

1. **Directory/Package Ownership Over Single-File Path Locks**:
   - When writing `/plan` blueprints or `swarm` worker briefs, assign each author an **exclusive directory or package glob** (e.g., `src/agent-composer/**`, `src/director/**`, `internal/ledger/**`) plus its public facade signature—**never** restrict a multi-concern feature to a single file path in the write-domain allowlist.
2. **Prioritize Active Churn Over Dormant Legacy**:
   - Inspect recent churn hotspots (`git log --since="90 days ago" --name-only --pretty=format: | sed '/^$/d' | sort | uniq -c | sort -rn | head -n 20`) and cross-reference `codegraph impact` — never rewrite stable untouched legacy files for cosmetic restructuring.
3. **Strangler Facade First**:
   - Lock existing caller signatures behind a thin public facade + characterization tests before extracting pure core modules underneath, then verify with native typecheckers, test suites, and `codegraph callers` + `rg`.
