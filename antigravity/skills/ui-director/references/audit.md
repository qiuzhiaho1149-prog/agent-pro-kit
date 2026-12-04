# Real-Browser Audit, Squint Test & AI-Tells Checklist

Load on demand at §5 (Tier 1+). Never certify UI quality from source code alone.

## 1. Cross-Client Capture & Machine Probe Recipes

Always capture real screenshots at `375x812`, `768x1024`, and `1440x900` (Tier 1: `375` & `1440`) plus every §4 state (`loading`, `empty`, `error`, `long/CJK`, `dark`), and run `scripts/ui-probe.js` inside the rendered page:

- **Antigravity**: Use the `browser` subagent to open the live local URL, resize viewports, capture full screenshots, inspect them via `read_file`, and execute the IIFE in `scripts/ui-probe.js` via JS evaluation.
- **Claude Code**: Use Playwright MCP (`browser_resize`, `browser_take_screenshot`, `browser_evaluate` pasting `scripts/ui-probe.js`) or headless Playwright script, then `Read` every PNG screenshot directly.
- **Codex**: Run headless Playwright (`npx playwright` / local Python Playwright) to save `375/768/1440` + state screenshots and print `page.evaluate(...)` JSON output of `scripts/ui-probe.js`, then inspect every screenshot before replying.

## 2. The 8px-Blur Squint Test

Inspect each `1440` and `375` screenshot mentally blurred (~8px Gaussian equivalent):
- Does ONE element stand out as the heaviest visual mass (the intended 1st read / primary CTA)?
- If 3+ cards or banners pull equal visual weight, flatten secondary borders/backgrounds and shrink secondary badge contrast until only the primary action dominates.

## 3. Structured AI-Tells Checklist (Inspect Every Item)

### Surface & Color
1. Zero unrequested purple/indigo/pink hero or card gradients.
2. Zero milky `backdrop-filter: blur(...)` over plain flat containers.
3. Zero neon/colored outer `box-shadow` glows around normal buttons or cards.
4. Off-palette colors = `0`; accent color appears ONLY on §2 allow-listed elements.
5. Sufficient contrast (`>=4.5:1` text, `>=3:1` interactive borders/icons).

### Layout & Container Diet
6. Zero boxed-in-boxed nesting (`<=1` border/shadow/bg layer per semantic group).
7. Inter-group spacing visibly `>=2x` intra-group spacing (hierarchy from space, not lines).
8. Not every section centered; asymmetry or structured grids fit the content.
9. Zero default 3-column `icon + title + blurb` marketing/feature grids unless data genuinely demands 3 peer tiles.
10. Zero horizontal overflow at `375px` (`scrollWidth <= clientWidth`).

### Typography, Data & Copy
11. `<=6` computed font sizes and `<=2` border radii across custom components.
12. Headline-to-body ratio matches genre (`>=1.5x` admin/workbench, `>=2x` consumer/editorial).
13. Numbers use `font-variant-numeric: tabular-nums` and right-align in table columns.
14. Real domain data shown (zero `Lorem ipsum`, `John Doe`, fake logos, or inflated vanity stats).
15. Zero hollow filler (`Seamless`, `Unlock`, `Supercharge`, `Elevate`, `赋能`, `闭环`, `抓手`).
16. Body prose wraps cleanly within `45–75ch`; long CJK/English labels truncate or wrap without clipping.

### Motion, Focus & States
17. Probe confirms `transitionAllCount = 0`; only `transform`/`opacity` animate under named tokens.
18. Zero idle/breathing animations looping continuously without active loading state.
19. `@media (prefers-reduced-motion: reduce)` preserves functional state legibility.
20. Every interactive control displays clear `hover`, `active`, `:focus-visible`, and `disabled` states.
21. Touch targets `>=44x44px` on `375px` mobile viewports.
22. Empty, loading, and error states each have actionable next steps rather than blank containers or raw stack traces.
23. Zero Emoji used in place of crisp icons; icon stroke weight matches across the view.

## 4. Defect Ledger & Breaker 1 / 3 Closure

- Log every issue as `Where (selector/screenshot) | Concrete Defect | Fix`.
- You may report `"Defect Ledger: none"` ONLY after explicitly listing the exact checks and viewports run.
- **Breaker 1**: Fix and re-shoot the same broken frames for at most **2 audit rounds**; report any unclosed item plainly to the user rather than looping.
- **Breaker 3 (Tier 3 Cold Audit)**: Pass ONLY screenshots + Thesis Card to a cold read-only reviewer (`independent-evaluator` / `codex exec -s read-only`); the reviewer never enters `poteto-mode` or spawns nested reviews.
