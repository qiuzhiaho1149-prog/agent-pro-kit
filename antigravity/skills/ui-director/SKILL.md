---
name: ui-director
description: "Directs UI/UX for any DOM interface (dashboards, SaaS apps, mobile web, editorial pages, tool workbenches): scouts the existing design system, locks one visual thesis and signature move, enforces token/hierarchy/state/motion invariants, and audits real browser screenshots + DOM probe output for AI-template tells. Activate when building, restyling, or reviewing UI. Skip for pure backend/API/DB logic, CLI scripts, or non-visual refactors; defer rendering to optical-sdf-ui (WebGL shaders) or protagonist-story-site (kinetic protagonist marketing sites)."
---

# UI Director

Default AI UI looks plastic for two reasons: every value is an unexamined default, and every element carries equal visual weight.
Replace defaults with deliberate decisions derived from this product's content, then verify them in a real browser. **No house style.**

## 0. Pick a Tier First (Proportionality)

| Tier | Scope | Run |
| :--- | :--- | :--- |
| **0 — Micro** | Copy tweak or bug fix in existing UI | Obey existing tokens; 1 screenshot of touched area. |
| **1 — Component** | Single control, filter bar, modal, or form block | §1 local scout + §4 its state row + §5 at 2 widths (`375` & `1440`). |
| **2 — Screen / Flow** | New page, workspace view, or multi-step UI flow | §1–§5 in full. |
| **3 — Redesign / Surface** | Brand-new surface or full visual overhaul | Tier 2 + extract reference rules (never motifs) + cold read-only reviewer. |

**Layering with specialists**: If `optical-sdf-ui` or `protagonist-story-site` is active, it owns the rendering layer and wins numeric ties; `ui-director` supplies only §1 Scout and §5 Footage Review. If `product-prd` ran earlier, import its `Trigger -> Behavior -> Fallback` directly into §4 State Matrix.

## 1. Scout — Existing System Wins
- Locate existing tokens, themes, and components first (CSS variables, Tailwind/theme config, component primitives); list file paths.
- Reuse before inventing. Every newly introduced token needs a 1-line reason why existing tokens cannot cover it.
- **Accept**: Diff adds `0` raw hex/px literals outside token files unless explicitly named in §2.

## 2. Thesis Card *(Tier 2+, <=5 lines before the first line of CSS)*
1. **Genre**: `admin` | `consumer-mobile` | `editorial` | `workbench` -> pull baseline numbers from `references/genre-profiles.md` (if existing tokens are complete, read only density & motion columns).
2. **Thesis**: One concrete sentence derived from *this* product's content (zero adjectives like "sleek/modern/clean").
3. **Signature Move**: ONE non-default visual/interaction decision implied by the thesis, reused consistently in `>=3` places.
4. **Accent**: The single signal color + its explicit allow-listed uses.
5. **Banned Here**: 2–3 generic defaults forbidden on this surface.
- **Deletion Test**: Remove the Signature Move mentally. If the page collapses back into an interchangeable template, rewrite the Thesis before coding.

## 3. Hard Invariants *(Brownfield: measure against existing tokens)*

| Lever | Rule | Verifiable Acceptance |
| :--- | :--- | :--- |
| **Scale closure** | `<=6` font sizes, one `4/8px` spacing scale, `<=2` border radii | `scripts/ui-probe.js` computed-style scan within bounds |
| **One focal point** | `1` primary CTA + `1` largest text per view; headline:body `>=2` (`admin >=1.5`) | Count `=1`; `8px`-blur squint shot shows heaviest mass on target |
| **Accent budget** | Accent strictly on allow-list; zero decorative gradients/glows | Off-palette colors `=0` |
| **Container diet** | Group by space first; `<=1` level border/shadow/bg nesting; inter-group gap `>=2x` intra-group gap | Zero boxed-in-boxed containers; gap ratio verified |
| **Real content** | Realistic data including longest, empty, and error cases; `tabular-nums` + right-aligned numbers | Zero lorem/marketing filler; `0` overflow at `375px` (`scrollWidth <= clientWidth`) |
| **Motion = state** | Named duration/easing tokens only; zero `transition: all`; zero idle loops; `prefers-reduced-motion` preserves meaning | Probe `transitionAll = 0`; media query present |
| **Touch & focus** | `hover` / `active` / `focus-visible` / `disabled` on every control; `>=44px` touch targets on mobile | `Tab` walkthrough shows visible focus at every stop |
| **Body legibility** | `45–75ch` prose width; contrast `>=4.5:1` text, `>=3:1` UI borders | Computed `max-width` & contrast pass |

## 4. Storyboard *(Tier 2+)*
- **Reading Order**: Name 1st / 2nd / 3rd focal read per screen, plus what is kept *deliberately quiet*.
- **State Matrix** (per data surface): `default` · `loading` · `empty` · `error` · `long/CJK` · `375px` · (`dark` if themed).
- **Transition List**: `state change -> duration token -> exact property moved` (`transform`/`opacity` only). Unlisted elements do not animate.

## 5. Review the Footage — Never Certify From Code
Load `references/audit.md` for Tier 1+.
1. Shoot real browser frames at `375 / 768 / 1440` (Tier 1: `375` & `1440`) plus every §4 state.
2. Open and inspect every screenshot; run `scripts/ui-probe.js` in the page context and check the AI-tells list in `references/audit.md`.
3. Output a **Defect Ledger** (`where | defect | fix`); you may write `"none"` ONLY after listing each check actually run.
4. Fix verified defects and re-shoot the exact same frames under **Breaker 1 (Max 2 Rounds)**; if anything remains after Round 2, report leftovers plainly.
5. **Tier 3 Cold Audit**: Hand ONLY screenshots + Thesis Card to a cold read-only reviewer (strictly obeying **Breaker 3 One-Way Isolation** — never activate `poteto-mode` or spawn nested reviews) and fix verified P0 defects.

## Banned AI Tells *(Unless Already Part of Existing Brand System)*
- Purple/indigo/pink hero gradients, gratuitous glassmorphism blur on flat UI, neon box-shadow glows
- Default 3-column `icon + title + blurb` card grid; centering every section symmetrically
- `rounded-xl + shadow + border` on every box; pill badges wrapped around every metric/number
- Emoji used as UI icons; mixed icon stroke styles; unexamined default font stacks with flat hierarchy
- `"Seamless / Unlock / Supercharge / Elevate / 赋能 / 闭环 / 抓手"` copy; fake logos/testimonials
- `hover:scale(1.05)` everywhere; `transition-all duration-300`
