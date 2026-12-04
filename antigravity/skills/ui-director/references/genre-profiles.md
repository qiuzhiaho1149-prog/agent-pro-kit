# UI Genre Profiles & Reference Rule Extraction

Load on demand at §2 ONLY for new screens or full redesigns without a complete existing design system.
If the repo already has complete tokens, read only **Density** and **Motion** to avoid conflicting with brownfield conventions.

## 1. Baseline Parameters by Genre (Parameters, Not a House Style)

| Parameter | `admin` (SaaS / Ops) | `consumer-mobile` | `editorial` (Reading / Content) | `workbench` (IDE / Pro Tool) |
| :--- | :--- | :--- | :--- | :--- |
| **Body Font / Ratio** | `13–14px`, headline `>=1.5x` | `16–17px`, headline `>=2.0x` | `18–20px`, headline `>=2.2x` | `12–13px` UI + `mono` metrics, `>=1.4x` |
| **Line Height & Measure** | `1.45`, table-first / `55–65ch` notes | `1.5`, `45–60ch` | `1.65–1.75`, strict `60–68ch` | `1.35–1.45`, compact inspector panes |
| **Spacing Grid & Density** | `4px` base (`8/16/24px` tiers), dense | `8px` base (`16/24/32px` breathability) | `8px` base, `>=48px` section breaks | `4px` base, tight split-pane gutters |
| **Max Radii Tokens** | `2` (`4px` controls, `8px` sheets) | `2` (`12px` cards, `9999px` pills/CTAs) | `2` (`0–2px` editorial crisp, `4px` media) | `2` (`2px` inputs, `6px` popovers) |
| **Motion Tokens** | `120ms` micro, `<=200ms` drawer; snappy | `250–360ms` damped spring (`transform`) | `0–180ms` reveal fades; zero bounce | `0–120ms` state snap; zero decorative motion |
| **Accent Discipline** | 1 primary CTA; semantic status (`ok`/`warn`/`err`) | 1 action tint + thumb-zone contrast | High-contrast ink + 1 underline/mark color | 1 active-selection ring; neutral chrome |
| **Layout Primitives** | Sticky filter rail + crisp tabular rows | Thumb-arc bottom sheet + single column feed | Asymmetric `1:2` column + margin annotations | Resizable split panes + command palette |

## 2. Concrete Signature Move Examples (Non-Cliché)

- **`admin`**:
  1. Replace card KPIs with a single hairline-ruled top telemetry strip (`tabular-nums`) wired to filter chips below.
  2. Use a sticky bottom/top batch-selection rail that only surfaces when `>=1` row is checked instead of static column buttons.
- **`consumer-mobile`**:
  1. Anchor primary actions in a persistent bottom thumb-arc bar with subtle spring detents instead of top-right hamburger menus.
  2. Render inline contextual undo toasts directly inside the mutated item slot rather than blocking confirmation modals.
- **`editorial`**:
  1. Pair crisp hairline margin-note callouts in a dedicated `1:2` rail with oversized `tabular-nums` section counters.
  2. Encode category/reading-state shifts with crisp 1px horizontal rules and typographic weight contrast instead of colored card boxes.
- **`workbench`**:
  1. Replace nested modal dialogs with keyboard-first `Cmd+K` command bars and zero-chrome `1px` splitters.
  2. Put live monospace execution/diff status right in the pane header gutter instead of floating toast spam.

## 3. Rules-Not-Motifs Extraction (Tier 3 Reference Study)

When adapting a user-supplied visual reference:
1. Extract **grammar rules** (type contrast ratio, surface separation method, palette polarity, whitespace cadence, state-transition timing).
2. Explicitly name and discard **literal motifs** (unique icons, specific mascots, decorative globes, brand fonts/logos).
3. Apply the **Deletion Test**: remove every reference motif; if the remaining layout still communicates *this* product's unique mechanic, it is translation rather than imitation.
