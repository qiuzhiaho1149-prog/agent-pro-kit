# Stage Pattern — fixed WebGL2 canvas + DOM seats

Framework-free. Port to React by creating the stage in an effect and calling `frame()` from one rAF
loop; never `setState` per frame or per pointer move.

## Layout contract

```html
<canvas id="stage-gl"></canvas>   <!-- position: fixed; inset: 0; z-index: 1; pointer-events: none -->
<canvas id="stage-2d"></canvas>   <!-- same, z-index: 2: hairlines, labels, tooltips -->
<main style="position: relative; z-index: 3">
  <section id="s1" class="scene">  <div class="copy">…</div> <div id="seat-1" class="vis-slot"></div> </section>
  <section id="s2" class="scene scrub" style="height: 230vh">
    <div class="sticky" style="position: sticky; top: 0; height: 100vh">…<div id="seat-2"></div></div>
  </section>
  …
</main>
```

Pointer handling lives on `window` (canvases stay `pointer-events: none`); ignore events whose
target is inside links, buttons, inputs, code, or dialogs.

## Scroll → scene weights

```js
const ease = (t) => t * t * (3 - 2 * t);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

function readScroll(sections, vh) {
  let sp = 0;
  for (let i = 1; i < sections.length; i++) {
    const top = sections[i].getBoundingClientRect().top;
    // hand-off completes before the section reaches the very top
    sp += ease(clamp((1 - top / vh - 0.08) / 0.8, 0, 1));
  }
  const weights = sections.map((_, k) => Math.max(0, 1 - Math.abs(sp - k)));
  const scrub = sections[1].getBoundingClientRect();
  const p2 = clamp(-scrub.top / Math.max(1, scrub.height - vh), 0, 1);
  return { sp, weights, p2 };
}
```

## Protagonist = weighted blend of seats

```js
// each scene writes seats[k] = { x, y, r } from its DOM seat rect (or a computed point inside it)
function blendOrb(seats, weights) {
  let x = 0, y = 0, r = 0, tw = 0;
  const fallback = seats.find(Boolean);
  weights.forEach((w, k) => {
    if (w <= 0) return;
    const s = seats[k] || fallback;
    x += s.x * w; y += s.y * w; r += s.r * w; tw += w;
  });
  return { x: x / tw, y: y / tw, r: r / tw };
}
```

Scenes that hold several balls (leaderboards, lanes) draw a placeholder at the protagonist's seat
with alpha `1 - weight`, so the hand-off looks like the object arriving.

Morphing between two adjacent layouts: interpolate positions between the two seat rects with the
same blend factor; scroll offsets cancel out and the content appears to transform in place.

## Instanced SDF discs (one draw call)

Per instance: `[cx, cy, r, kind] [r, g, b, a] [thickness, -, -, -]`, quad corners `(-1..1)`,
divisor 1, premultiplied alpha, `blendFunc(ONE, ONE_MINUS_SRC_ALPHA)`.

```glsl
// fragment, CSS-px space; aa ≈ 0.55 / dpr + 0.3
if (kind < 0.5)      a = 1.0 - smoothstep(r - aa, r + aa, d);                      // fill
else if (kind < 1.5) a = 1.0 - smoothstep(t*0.5 - aa, t*0.5 + aa, abs(d - (r - t*0.5))); // ring
else {                                                                              // halftone sphere
  a = 1.0 - smoothstep(r - aa, r + aa, d);
  vec2 q = local / r; vec3 n = normalize(vec3(q, sqrt(max(0.0, 1.0 - dot(q, q)))));
  float lit = clamp(dot(n, normalize(vec3(-0.5, -0.62, 0.6))), 0.0, 1.0);   // y-down: light from upper-left
  float cell = max(2.4, r * 0.115);
  vec2 g = mod(mat2(0.7071, -0.7071, 0.7071, 0.7071) * local, cell) - 0.5 * cell;
  float rd = cell * 0.52 * sqrt(clamp((1.0 - lit) * 1.18 - 0.1, 0.0, 1.0));
  col = mix(fill, shadowInk, 1.0 - smoothstep(rd - aa, rd + aa, length(g)));
}
```

Encodings that worked: bar length = amount; dot size inside the bar = concentration;
fill → hollow ring = real → fake; one signal color = danger / current / you.

## Data adapter contract

- One file, `MODE: 'demo' | 'live'`, `API_BASE`; every method returns the same normalized shape in
  both modes and falls back to demo on network / CORS / non-200 with a console warning.
- UI code never touches raw backend JSON.
- Timestamps are UTC end to end.
- Demo-only helpers (e.g. "fast-forward to result") are named as such and listed in the handoff.

## Theme switch with a real wipe

```js
const vt = document.startViewTransition(applyTheme);   // applyTheme also re-reads CSS tokens into the stage
vt.ready.then(() => document.documentElement.animate(
  { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`] },
  { duration: 620, easing: 'cubic-bezier(.2,.8,.2,1)', pseudoElement: '::view-transition-new(root)' }
));
// CSS during the wipe: ::view-transition-old(root), ::view-transition-new(root) { animation: none; mix-blend-mode: normal; }
```
