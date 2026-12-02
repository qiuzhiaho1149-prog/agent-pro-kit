---
name: optical-sdf-ui
description: "Builds darkroom optical UIs, liquid-crystal glass bevels, GPU analytical SDF gauges, shutter blur, and zero-slip WebGPU/WebGL2 + DOM scroll sync at 60-120 FPS. Activate for shader UIs, refractive glass controls, visual instruments, or WebGL-DOM scroll sync."
---

# Optical SDF & Kinetic Darkroom UI SOP

## 1. Rendering Stack Selection Matrix (Zero Wrong-Tool Compromises)

Never ask CSS to simulate physical optics, and never pull `Three.js` (~600 KB overhead, polygon facets, blurry mipmap transmission) for precision 2D/2.5D instruments:

| Visual Layer | Winning Primitive | Why Alternatives Fail |
| :--- | :--- | :--- |
| **Thick Glass Bevels, Curved Meniscus Refraction, Radial Gauges, Spatial Maps** | **Hand-written WebGPU (`WGSL`) + WebGL2 (`GLSL 300 es`) Analytical SDF Shaders** | CSS `backdrop-filter` lacks surface normals (no Snell bending, Cauchy dispersion, or TIR dark moat). |
| **Typography, Rolling Odometers, Focus-Wipe Reveals, Hairline Icons** | **Native DOM Text + Inline SVG `<feGaussianBlur stdDeviation="dx dy">` + Alpha Aperture Masks** | Native OS subpixel text beats canvas text; SVG `stdDeviation="0 vy"` or `"vx 0"` gives 1D directional shutter blur without isotropic CSS blobs. |
| **Tabular Inspection & Semantic Controls** | **Semantic HTML (`<table>`, `<button>`, ARIA) inside Atomic Scroll-Synced Viewport** | Preserves keyboard nav, screen readers, text selection, and native trackpad momentum. |

## 2. Five Non-Negotiable Optical Physics Laws

1. **Law 1 — Cylindrical Double-Wall Machined Glass Bevel (~5.5px tube, zero for `d < -5.8px`)**:
   - Compute exact analytical $G^2$ superellipse normal $\vec{g} = \nabla d$ (never `rel / halfExt`) so corner curvature $C = 4 g_x^2 g_y^2 = \sin^2(2\theta)$ is `0.0` on straight runs and `1.0` at $45^\circ$ corners.
   - Tint straight edges cool steel-sapphire (`vec3(0.36, 0.50, 0.82)`, `B > G > R`, never chalky `#ffffff`), shifting to silver-ice (`vec3(0.88, 0.93, 1.00)`) on corner caustics (`d in [0, +5.5px]`, straight sides keep `0.000` outer spill).
   - Separate **Outer Rail (`d = 0.0px`)** and **Inner Sapphire Rail (`d ~ -3.85px`, `60%-70%` brightness, never `< 0.008` linear)** with a **Dark TIR Channel (`d ~ -1.95px`)** plus Pass-2 `uSceneTex` bevel refraction over `d in [-5.0, +0.4]px`.
2. **Law 2 — 3D Spherical-Dome Snell Meniscus Over Authentic Pass-1 Content**:
   - Refract real Pass-1 pixels (`refract(I, N, 1.0 / 1.52)` + 5-band Cauchy dispersion), never fake background dots behind text labels.
   - For segmented text bars, rasterize native OS labels into a `1:1` DPR GPU atlas (`uSegTextTex`, `pow(alpha, 1.82)`, zero per-frame re-uploads) alongside concentric track rails and divider ticks, then set DOM `<button>` text to `color: transparent`.
   - Maintain plano-convex sharpness: `baseUvOffset == (0, 0)` and `dispScale == 0` in the stationary center crown (`12px` CJK/Latin glyphs crisp `< 0.90` linear), ramping refraction + dispersion across the outer `8px` rim and during motion (`speed > 0`).
3. **Law 3 — Smoked-Titanium Restraint vs. Transient Voice Glow**:
   - Persistent containers stay at `0.005–0.032` linear (`~9%–21%` sRGB hairline, zero `> 0.04` linear milky inner fog, zero outer spill). Reserve rim sweeps for transient `<= 280ms` scans or Coral fault alerts; delay `setPointerCapture` on sliders until drag `> 5px`.
4. **Law 4 — Shutter-Angle Velocity Motion Blur & Soft Aperture Masks**:
   - Stretch moving lenses along velocity $\hat{v}$ (`1 + min(0.18, speed * 2e-4)`), squash perpendicularly (`1 / sqrt(stretch)`), and trail a 5-tap echo opposite $\hat{v}$.
   - Roll digits with vertical SVG shutter blur (`stdDeviation="0, vy"`) + soft alpha aperture edges (never bare `overflow: hidden`), and transition state headlines via horizontal focus wipe (`stdDeviation="vx, 0"` -> `0`).
5. **Law 5 — Darkroom Contrast & Selective Bloom Separation**:
   - Calibrated obsidian ground (`#050608`–`#0b0d14`, never `#000000`). Keep `90%` of pixels matte below the HDR bloom knee (`0.96+`); keep dense heatmaps/depth ladders strictly zero-glow; reserve `> 1.0` bloom for active wave crests, dial tips, and glints, finished with ACES filmic tone-mapping + IGN dithering.

## 3. Zero-Slip WebGL + Scrollable DOM (`Sticky Viewport + Atomic Commit`)

Prevent GPU compositor scroll desync (`15–60px` lag on `overflow-y: auto` vs fixed `<canvas>`):
1. Outer `.scroll-host` (`overflow-y: auto; overscroll-behavior-y: none;`) wraps a `ResizeObserver`-synced `.scroll-spacer`.
2. Inside `.scroll-spacer`, pin `.sticky-viewport` (`position: sticky; top: 0; height: 100%; overflow: hidden;`) so the compositor never translates `.scroll-world` independently.
3. In `OpticalEngine.onFrame(rAF)` perform one atomic commit: read `sy = scrollHost.scrollTop` once (`O(1)`), apply `scrollWorld.style.transform = translate3d(0, ${-sy}px, 0)`, compute `screenTop = baseDocTop - sy` from layout-cached rects, and scissor scrollable SDF/dot/lens passes below `headerBottomPx` while keeping `focusLayer = 2` headers/modals unclipped.

## 4. Universal Performance & Compatibility Checklist

1. **Multi-Tier FBO Fallback**: Check `gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE` on `RGBA16F`; fall back cleanly to gamma-aware `RGBA8` (or CSS/2D when WebGL2 is unavailable).
2. **Cull Offscreen & Inactive Work**: Skip SDF evaluation outside element bounds (`+22px` margin) and inactive tabs; keep CPU JS `< 0.15ms`/frame and UBO uploads `< 8 KB`/frame.
3. **Zero Main-Thread Hover Jank**: Update `120Hz` `pointermove` crosshairs/probes via refs and GPU uniforms—never call React `setState` per pointer tick.
4. **Lifecycle Hygiene**: Pause `rAF` when `document.hidden === true`; cap render-target pixels (`<= 3.8M px`) on 4K/5K displays.

## References
- Empirical measurements, equations, and failure diagnostics: [references/optical-physics-calibration.md](./references/optical-physics-calibration.md)
- Copy-paste GLSL/WGSL bevel, Snell meniscus, polar dial, and scroll-sync kernels: [references/shader-recipes.md](./references/shader-recipes.md)
