---
name: interrogate
description: Adversarial multi-model code and design review where only run-proven P0 findings survive. Use for /interrogate or skeptical audits.
---

# Official interrogate Entry

1. Read `~/.gemini/config/pstack-official/skills/interrogate/SKILL.md` and `~/.gemini/config/pstack-adapters/antigravity.md` (`~/.gemini/config/pstack-models.md` panel).
2. Enforce Circuit Breakers 1-3: max 2 rounds (Round 2 locked to Round 1 fixes + new-diff P0s), P0-only blocking with live run-proof (`P1/P2` as non-blocking notes), and one-way reviewer isolation (auditors NEVER recurse into `poteto-mode`).
