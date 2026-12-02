---
name: protagonist-story-site
description: "Redesigns product/marketing sites in a reference's art direction without imitation: audit product, extract rules (not motifs), anchor ONE protagonist object on a fixed WebGL2 canvas to DOM seats. Activate when a site feels cheap/wordy or when building a kinetic story page."
---

# Protagonist Story Site — Design Method

The goal is never "look like the reference". It is: **one object the visitor remembers, doing the
product's real job, in the reference's grammar.**

## 1. Audit the territory first (primary evidence, not summaries)
1. Screenshot every route of the existing product at 1440×900. Inventory: features, data fields,
   unique moats, monetization, and concrete defects (clipping, overlap, contradictions, 404s).
2. Write down the **1–3 things only this product can show**. Those become scenes; everything else
   moves to tool views or docs.
3. Screenshot the reference live (its current version may differ from memory) and read its code:
   palette constants, type system, shader / animation parameters.

## 2. Extract rules, not motifs
For each reference trait, write it as a rule and separately name the literal motif.
- Rule examples: "two-tone print polarity", "one huge numeral per view", "halftone encodes a scalar",
  "state changes via geometric mask wipes", "physics on drag".
- Motif examples: a globe, a logo shape, a specific countdown layout. **Never transplant motifs.**
- **Deletion test**: remove every reference motif from your design. If it still means something
  about *this* product, it is translation; if it collapses, it was imitation.

## 3. Find the protagonist
Ask: *what is the physical picture of the product's core mechanic?* Make it one object.
- Market data → the price is a ball moving between walls of risk.
- Logistics → the parcel is a dot travelling a route that bends around delays.
- Security → the request is a particle passing (or failing) a sequence of gates.
Then storyboard: **every section is the same object in a different situation**
(see → trust → verify → compete → buy is a strong default arc). The object physically travels
between sections; decoration that does not represent data is cut.

## 4. Storyboard rules (kills "cheap + tiring + wordy")
- One idea per viewport (≈100vh). Per scene at most: 1 headline + 1 sentence + 1 action.
- Exactly **one giant number** per scene; it must be live or scroll-driven, never decorative.
- Backend vocabulary (node, API names, algorithms, internal metrics) stays off marketing surfaces.
- Show selling points as interactions, not tables: a draggable what-if, a scrubbed reveal,
  a "simulate it yourself" run, a receipt printer for usage-based pricing, a cost calculator with
  its cap visibly flattening.
- Pricing: ≤ 3 cards + one "need more? talk to us" line.

## 5. Visual system (keep it this small)
- **Type**: 4 levels only — giant numeral (mono, ~120–168px, −0.05em), headline (40–56px, 600),
  body (15px/1.6), label (12px, sentence case). Monospace only for numbers. Bundle the Latin
  fonts locally (check license); use system CJK fonts (full CJK files are multi-MB).
- **Color**: monochrome ink/paper + ONE signal color with an explicit allow-list of uses
  (e.g. danger, current signal, "you"). Encode categories by position before color. Tool views
  may keep domain conventions (e.g. muted red/green).
- **Space**: whitespace groups content; remove most hairline frames and almost all pills.
- **Theme**: follow the OS by default; a quiet toggle in the footer; switch via
  `document.startViewTransition` + circular `clip-path` from the click point.

## 6. Motion rules
1. Motion means data changed. No idle spinning text, no always-on effects.
2. Exactly one ambient motion (the protagonist reacting to live data).
3. Big events (reveal, breach, submit) get physics — spring, squash, shards — and finish < 1s.
4. `prefers-reduced-motion`: keep meaning, drop movement.

## 7. Engineering pattern
Details and code: [references/stage-pattern.md](./references/stage-pattern.md).
- One fixed full-screen WebGL2 canvas (+ a 2D overlay canvas for hairlines/labels) behind the DOM.
- Each scene places an empty DOM **seat** element; the stage reads `getBoundingClientRect()` each
  frame, so visuals scroll with the page and layout stays in CSS.
- Scene weights from section tops, with an **early hand-off band** so a seat is never pulled by a
  neighbour when the section sits a few px off the top.
- Scrubbed scenes = tall section + `position: sticky` inner; progress = `-top / (height - vh)`.
- Draw everything as instanced SDF discs (fill / ring / halftone-shaded sphere): thousands of dots,
  crisp at any DPR, tiny code.
- Colors come from CSS custom properties (read on theme change); JS never hard-codes colors.
- DOM over the canvas must be transparent where a seat is, or it hides the protagonist.
- All data flows through one adapter file with `demo | live` modes and per-endpoint fallback.
  Never fabricate history the backend did not provide; draw the unobserved part as a faint connector.

## 8. Verification loop
Screenshot each scene at exact scroll positions (scene top = 0, scrub 0 / 50 / 100%), plus drag,
reveal, light theme, and the second language. Read every screenshot yourself. Common failures:
- labels hidden under the protagonist's chip; hints overlapping data rows
- protagonist offset because a neighbour scene still has weight
- opaque DOM panels covering canvas seats
- code blocks clipping; chart labels colliding; legends over axes
- visual scale fudges that invert meaning (two quantities that are compared must share one scale)
- stale ES modules: version-stamp the imports, not only the entry script

## 9. Delivery
Folder + zip + `HANDOFF.md` (how to run, which single file to edit for live data, field-by-field
contract, demo-only pieces to remove) + OpenAPI spec. Verify the zip (`unzip -t`), and confirm no
files leaked into unrelated repositories.

## Dead ends (do not repeat)
- Transplanting the reference's hero object (it reads as a costume, not a product).
- Rotating typographic rings around a dial: unreadable, and the motion means nothing.
- Five accent colors and a pill on every number: reads as cheap and noisy.
- Instant theme flip with an overlay pulse on top: reads as a flicker, not a wipe.
- Multiplying one series by a constant "to look better": it silently inverts the story.
