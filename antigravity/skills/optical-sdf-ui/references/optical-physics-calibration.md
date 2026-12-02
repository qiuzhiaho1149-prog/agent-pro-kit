# Optical Physics Calibration & Empirical Failure Diagnostics

Reference notes backing [../SKILL.md](../SKILL.md) Laws 1–5; load when deriving bevel/meniscus attenuation curves or auditing refractive UI regressions. See [shader-recipes.md](./shader-recipes.md) for copy-paste GLSL/WGSL kernels.

## 1. Law 1 — Measured Darkroom Glass Cross-Sections & Attenuation Equations

Empirical RGB cross-sections (`Priority Card @5.87s`, `Empty Glass Capsule @16.80s`, `Large Capsule @18.90s`) show a real darkroom glass perimeter is neither a flat `1px` white CSS border nor an interior gray fog—it is a **`~5.5px` cylindrical glass tube wall** over signed distance $d$ ($d=0$ outer edge, $d<0$ interior, strictly `0.0` for $d < -5.8\text{px}$):

1. **Exact Analytical $G^2$ Superellipse Normal ($\vec{g} = \nabla d$)**:
   - **Failure mode**: Approximating $\nabla d$ as `rel / halfExt` falsely illuminates half of every straight horizontal/vertical run.
   - **Fix**: Compute exact analytical superellipse gradient $\vec{g} = \nabla d$ so corner curvature $C = 4 g_x^2 g_y^2 = \sin^2(2\theta)$ is `0.0` on straight runs and peaks at `1.0` exclusively on $45^\circ$ curved corners.
2. **Dichroic Sapphire-to-Ice Transitions**:
   - Straight non-grazing wall sections reflect cool smoked steel-sapphire `vec3(0.36, 0.50, 0.82)` (`B > G > R`, never chalky `#ffffff`), mixing smoothly toward silver-ice `vec3(0.88, 0.93, 1.00)` solely where curved corners ($C \to 1$) graze studio key/rim lights.
3. **Dual Parallel Cylindrical Rails + Dark TIR Channel**:
   - **Outer Specular Lip ($d = 0.0\text{px}$)**: $\exp(-(d / 0.68)^2)$.
   - **Dark Internal Glass-Thickness Channel ($d \approx -1.95\text{px}$)**: Attenuate luminance by $1 - 0.76\exp(-((d + 1.95) / 0.80)^2)$ so viewers perceive a `~3.8px` wall (`RGB ~ 8,10,16` between rails).
   - **Inner Sapphire Reflection Rail ($d \approx -3.85\text{px}$)**: $\exp(-((d + 3.85) / 0.76)^2)$ at `~60%–70%` of outer rail brightness (never crush below `0.008` linear, or the double wall collapses to a `1px` wire), paired with Pass-2 `uSceneTex` bevel refraction over $d \in [-5.0, +0.4]\text{px}$.
4. **Corner-Only Grazing Caustic ($d \in [0, +5.5\text{px}]$)**:
   - Multiply external grazing sheen by `cornerSpec` ($C \cdot \text{graze}$) so $45^\circ$ corners carry a crisp `5px` caustic while straight sides keep `0.000` outer spill.

## 2. Law 2 — Spherical-Dome Snell Meniscus & Segmented Atlas Diagnostics

Snell refraction (`refract(I, N, 1.0 / 1.52)`) and 5-band Cauchy dispersion bend only pixels already inside Pass 1 (`uSceneTex`); DOM `<button>` text and CSS borders sit *above* `<canvas>` and remain unbent unless rasterized into Pass 1:

1. **Zero Cargo-Cult Polka Dots Over Text**:
   - Over dot-matrix telemetry, a lens refracts dots. Over a **text segmented bar**, never inject fake background dots behind text labels.
   - Instead, rasterize native OS segment labels into a `1:1` physical-DPR GPU texture atlas (`uSegTextTex`, linear-light gamma corrected with `pow(alpha, 1.82)`, zero per-frame re-uploads) together with concentric double-wall sapphire track rails and segment divider ticks in Pass 1 (`uSceneTex`). Once uploaded, switch DOM `<button>` text to `color: transparent` to keep click, drag, keyboard, ARIA, and Find-in-Page 100% functional.
2. **Plano-Convex Loupe Optical Profile (`0.0px` Stationary Text Blur)**:
   - In the flat central reading crown at rest, keep `baseUvOffset == (0, 0)` and `dispScale == 0` so `12px` CJK/Latin glyphs stay 100% pixel-grid sharp below the HDR bloom knee (`< 0.90` linear).
   - Ramp Snell bending + 5-band Cauchy dispersion smoothly across the outer `8px` curved meniscus and during sliding velocity (`speed > 0`).

## 3. Law 3 — Transient Voice Glow Anti-Pattern vs. Persistent Glass

Reference motion reels often illuminate a card with a thick milky-white frosted inner aura *only* during active voice speech. Copying that `> 0.04` linear (`> 23%` sRGB) inner fog or outer halo onto persistent telemetry panels ruins darkroom contrast. Keep static frames at `0.005–0.032` linear (`~9%–21%` sRGB smoked-titanium hairline, zero inner fog, zero outer spill), reserve rim sweeps for transient `<= 280ms` user-triggered scans or active fault Coral alerts, and delay `setPointerCapture` on segmented sliders until pointer travel exceeds `5px` so stationary button clicks never get swallowed.
