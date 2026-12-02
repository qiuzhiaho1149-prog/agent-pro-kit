# Standard Project Scaffolding Templates

## 1. Standard `<workspace>/GEMINI.md` Skeleton (Keep Lean & High-Signal; `< 60` Lines)

*(Follow attention-aware context engineering: record only systemic invariants, non-obvious gotchas, open unknowns gates, and immutable verifiers—never pad with obvious directory prose.)*

```markdown
# Project: <Project Name>

## 1. Systemic Objective & Falsifiable Success Criteria
- **North Star Outcome**: <What systemic capability or outcome this project delivers>
- **Falsifiable Verification**: <Exact executable tests, benchmarks, or empirical thresholds that prove success>

## 2. Hard Constraints & Non-Obvious Gotchas
- **Environment & Boundary Constraints**: <Hardware, latency, protocol, isolation, or safety constraints>
- **Known Gotchas**: <Only non-obvious traps where default assumptions fail>
- **Open Unknowns Gate**: Before building unverified subsystems, surface conflicts between assumptions and primary artifacts (`notes/` or prototype spikes) and align before full implementation.

## 3. Verification & Memory Hygiene
- **Primary Artifacts & Verifiers**: <Commands to run tests/benchmarks; never weaken verifiers to pass>
- **State & Negative Memory**: Keep `STATE.md` (`< 80` lines) current at milestone boundaries; log every falsified hypothesis or rejected design permanently in `DEAD_ENDS.md` with evidence and failure mechanics.
```

---

## 2. Shared Hook Infrastructure (All Long-Running Projects)

### `.agents/hooks.json`
*(Hook commands execute with `<workspace>/.agents` as their working directory. Never emit `metadata` keys in hook JSON.)*
```json
{
  "state-handoff": {
    "SessionStart": [
      {
        "type": "command",
        "command": "./scripts/session-context.sh",
        "timeout": 5
      }
    ]
  }
}
```

### `.agents/scripts/session-context.sh`
```sh
#!/bin/sh
set -eu

STATE_FILE="../STATE.md"
DEAD_FILE="../DEAD_ENDS.md"
NL='
'
PAYLOAD=""

if [ -f "$STATE_FILE" ]; then
  PAYLOAD="[Active Project STATE.md]${NL}$(head -n 80 "$STATE_FILE")${NL}"
fi
if [ -f "$DEAD_FILE" ]; then
  PAYLOAD="${PAYLOAD}${NL}[Falsified Approaches / DEAD_ENDS.md]${NL}$(tail -n 40 "$DEAD_FILE")"
fi

if [ -n "$PAYLOAD" ]; then
  JQ_BIN=""
  for candidate in /usr/bin/jq "$HOME/.homebrew/bin/jq" /opt/homebrew/bin/jq /usr/local/bin/jq; do
    if [ -x "$candidate" ]; then
      JQ_BIN="$candidate"
      break
    fi
  done
  if [ -n "$JQ_BIN" ]; then
    printf '%s' "$PAYLOAD" | "$JQ_BIN" -Rs '{injectSteps: [{systemMessage: {systemMessage: .}}]}'
  else
    printf '%s' "$PAYLOAD" | /usr/bin/python3 -c 'import json,sys; print(json.dumps({"injectSteps":[{"systemMessage":{"systemMessage":sys.stdin.read()}}]}))'
  fi
else
  printf '{}'
fi
```

---

## 3. Structural Archetypes (100% Domain-Neutral)

### Archetype A: Exploratory Research & Strategy (`exploratory-research`)
```text
<slug>/
├── .gitignore                        # Ignore .codegraph/, .codegraph-init.lock/, .env*, scratch/
├── .nocodegraph                      # Keeps pure strategy/document workspaces unindexed
├── GEMINI.md
├── STATE.md
├── DEAD_ENDS.md
├── .agents/
│   ├── hooks.json
│   ├── scripts/session-context.sh
│   └── rules/evaluation-rubric.md    # trigger: model_decision
├── sources/                          # Raw primary papers, specs, benchmarks, teardowns
├── notes/                            # Exploratory working notes & unknowns excavation
├── architecture/                     # Validated synthesis (starts with INDEX.md)
├── prototypes/                       # Throwaway spikes to test tacit criteria
└── audits/                           # Evidence-grounded independent review reports
```

### Archetype B: Data-Intensive Modeling & Iterative Experimentation (`empirical-modeling`)
```text
<slug>/
├── .gitignore                        # Ignore data/, .codegraph/, .codegraph-init.lock/, .env*, *.parquet, *.arrow, *.db, checkpoints
├── GEMINI.md                         # Objective, temporal/holdout boundary, cost/latency baseline
├── STATE.md
├── DEAD_ENDS.md                      # Permanent ledger of falsified hypotheses & failed regimes
├── .agents/
│   ├── hooks.json                    # SessionStart + PreToolUse guard protecting live secrets & holdout data
│   ├── scripts/
│   │   ├── session-context.sh
│   │   └── safety-gate.sh
│   └── rules/
│       ├── causality-and-holdout.md  # trigger: glob -> "**/src/**, **/models/**, **/sim/**, **/experiments/**"
│       └── evaluation-rubric.md      # trigger: model_decision
├── data/                             # Gitignored; read-only raw datasets & locked holdout splits
├── hypotheses/                       # Pre-registered hypotheses & falsification criteria before runs
├── src/                              # Pure deterministic core separated from data/runtime I/O shells
├── experiments/                      # Immutable reproducible experiment configs & metrics
└── audits/                           # Leakage, perturbation-robustness, and failure-mode audits
```
- **Safety Gate (`safety-gate.sh`)**: `PreToolUse` hook returning `{"decision": "deny", "reason": "..."}` if a command attempts to read live secret files (`.env.live`), mutate locked holdout directories (`data/holdout_locked/`), or hit production endpoints during offline evaluation.
- **Perturbation Robustness**: Validate models/simulations under input, timing, and boundary perturbations rather than a single static trajectory, while keeping the core evaluator strictly immutable.

### Archetype C: Software & Systems Engineering (`systems-engineering`)
```text
<slug>/
├── .gitignore                        # Ignore .codegraph/, .codegraph-init.lock/, repos/, worktrees/, node_modules/, dist/, .env*
├── GEMINI.md                         # Stack, build/test commands, core invariants & gotchas
├── STATE.md
├── DEAD_ENDS.md
├── .agents/
│   ├── hooks.json
│   ├── scripts/session-context.sh
│   └── rules/domain-rubric.md        # trigger: model_decision (project-specific failure modes)
├── docs/specs/
├── src/ (or cmd/ + internal/)        # Vertical-slice deep modules (narrow facade + pure core + I/O shell)
├── tests/
└── audits/
```
*(Note: Source-code modularity rules activate automatically via global `core-harness/rules/code-modularity.md`; no duplicate boilerplate file is needed unless the project adds custom language constraints.)*
