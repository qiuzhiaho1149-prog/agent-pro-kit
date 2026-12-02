# pstack model configuration

Official upstream `cursor/plugins/pstack v0.15.50` (`~/.gemini/config/pstack-official/`) paired with zero-hook semantic front-door `plugins/pstack/rules/pstack-router.md`, Antigravity adapter `~/.gemini/config/pstack-adapters/antigravity.md`, and 4 anti-infinite-loop circuit breakers (max 2 audit rounds, P0-only blocking, one-way reviewer isolation, >=2 P0 recurrence bar for CI gates).

`invoke_subagent` `Model` enum: `inherit`, `flash_lite`, `flash`, `pro` (`pro` = Carbon/Neon XHigh; `inherit-parent` = Hydrogen XHigh / parent tier; `flash` = fast recon).

panel vendors: any

feature, refactoring: inherit-parent
bug-fix: pro
perf-issue: pro
hillclimb: pro
judgment and prose: pro
strongest judgment: pro
arena runners: pro, inherit-parent, flash
arena cross-judge pool: pro
swarm workers: inherit-parent
interrogate reviewers: pro, inherit-parent
no-comments reviewer: flash

session hook: off
