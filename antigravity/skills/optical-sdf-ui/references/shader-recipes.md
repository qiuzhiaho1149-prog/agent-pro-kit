# Optical SDF Shader & Scroll-Sync Recipes

## 1. Cylindrical Double-Wall Machined Glass Border + Bevel Refraction (Pass 2 GLSL)

Evaluate strictly within the perimeter tube `d in [-5.8, +6.2]` (`0` interior fog for `d < -5.8`):

```glsl
float cr = min(cornerRadius, min(halfExt.x, halfExt.y));
float d = sdSuperellipseBox(rel, halfExt, cr);
if (d >= -5.8 && d <= 6.2) {
  float insideMask = 1.0 - smoothstep(-0.65, 0.65, d);
  // Exact analytical G2 superellipse outward normal + corner curvature factor (1.0 at 45-deg corners, 0.0 on straight edges!)
  vec2 q = abs(rel) - halfExt + vec2(cr);
  vec2 qp = max(q, vec2(0.0));
  vec2 sgn = sign(rel + vec2(1e-5));
  vec2 gradD = (qp.x > 0.0 && qp.y > 0.0)
    ? normalize(sgn * pow(qp, vec2(3.2)) + vec2(1e-5, 0.0))
    : ((q.x > q.y) ? vec2(sgn.x, 0.0) : vec2(0.0, sgn.y));
  float cornerCurve = 4.0 * gradD.x * gradD.x * gradD.y * gradD.y;

  // 1) Pass-2 cylindrical bevel refraction of uSceneTex (couples nearby dots/arcs into glass wall)
  float bevelZone = smoothstep(-5.2, -3.6, d) * (1.0 - smoothstep(0.1, 0.75, d));
  if (bevelZone > 0.01) {
    vec2 bevelUvShift = vec2(gradD.x, -gradD.y) * (-3.6 * bevelZone) / vp;
    col = mix(col, texture(uSceneTex, clamp(vUv + bevelUvShift, 0.001, 0.999)).rgb * 1.16, bevelZone * 0.58);
  }

  // 2) Deep dark TIR glass-thickness channel at d = -1.95px
  float tirChannel = exp(-pow((d + 1.95) / 0.80, 2.0)) * insideMask;
  col *= (1.0 - 0.76 * tirChannel);

  // 3) Dual parallel cylindrical rails (d = 0.0px outer & d = -3.85px inner) + Dichroic Sapphire->Ice tint
  float tlGraze = max(0.0, dot(gradD, normalize(vec2(-0.58, -0.81))));
  float brGraze = max(0.0, dot(gradD, normalize(vec2(0.62, 0.78))));
  float cornerSpec = cornerCurve * (0.72 * pow(tlGraze, 1.55) + 0.46 * pow(brGraze, 1.75) + 0.16);
  float wallSheen = 0.24 * pow(tlGraze, 2.2) + 0.14 * pow(brGraze, 2.4);

  float outerRail = exp(-pow(d / 0.68, 2.0));
  float innerRail = exp(-pow((d + 3.85) / 0.76, 2.0)) * insideMask;
  float glassBody = exp(-pow((d + 2.0) / 2.05, 2.0)) * (1.0 - 0.80 * tirChannel) * insideMask;
  float cornerAura = (d > 0.0) ? exp(-d * 0.62) * cornerSpec * 0.026 : 0.0;

  vec3 glassCol = mix(vec3(0.36, 0.50, 0.82), vec3(0.88, 0.93, 1.00), clamp(cornerSpec * 1.15, 0.0, 1.0));
  col += glassCol * (outerRail * (0.015 + 0.025 * wallSheen + 0.135 * cornerSpec)
    + innerRail * (0.0105 + 0.016 * wallSheen + 0.068 * cornerSpec)
    + glassBody * (0.0030 + 0.0085 * cornerSpec) + cornerAura);
}
```

## 2. 3D Spherical-Dome Snell Meniscus + TIR Moat + Softbox Arc (GLSL)

```glsl
float bevelW = max(6.0, min(halfExt.x, halfExt.y) * 0.42);
float rimU = clamp(-dLead / bevelW, 0.0, 1.0); // 0 at outer edge, 1 at flat core
float domeZ = sqrt(max(0.02, 1.0 - pow(1.0 - rimU, 2.0)));
vec3 N = normalize(vec3(grad2 * sqrt(max(0.0, 1.0 - domeZ * domeZ)), domeZ));

vec3 refrRay = refract(vec3(0.0, 0.0, -1.0), N, 1.0 / 1.50);
vec2 edgeBendPx = refrRay.xy * bevelW * 1.65;
vec2 coreMagPx = -pLocal * 0.28 * domeZ;
vec2 uvShift = (coreMagPx + edgeBendPx) / vp;
uvShift.y = -uvShift.y;

// Total-Internal-Reflection dark separation moat right inside outer rim (-2.6 .. -0.8px)
float tirMoat = 1.0 - 0.62 * exp(-pow((dLead + 1.65) / 0.95, 2.0));

// Overhead studio softbox reflection across upper curved dome
float softboxArc = exp(-pow((N.y + 0.58) / 0.28, 2.0)) * smoothstep(0.55, 0.0, abs(N.x)) * (1.0 - domeZ * 0.65);
```

## 3. Analytical Polar SDF Radial Optical Dial (Zero Polygon Facets)

```glsl
// p = pxPos - dialCenter; R = min(halfExt.x, halfExt.y) - 6.0;
// Sweep 270 deg from bottom-left (135 deg) clockwise to bottom-right (45 deg)
float r = length(p);
float ang = atan(p.y, p.x); // -PI..PI (0 = right, PI/2 = down in screen coords)
float relAng = mod(ang - 2.3561945 + 6.2831853, 6.2831853); // 0 .. 2*PI from 135 deg
float sweepSpan = 4.712389; // 270 deg
float uArc = clamp(relAng / sweepSpan, 0.0, 1.0);
bool inSweep = relAng <= sweepSpan;

// Outer primary arc + 36 analytical micro-ticks + inner secondary arc
float dOuter = abs(r - R) - 2.6;
float dInner = abs(r - (R - 9.5)) - 1.6;
float tickWave = abs(fract(uArc * 36.0) - 0.5);
```

## 4. Atomic Zero-Slip Scroll Sync (`SceneRegistry` + `OpticalEngine`)

```ts
// Measured only when ResizeObserver marks layoutDirty:
const r = el.getBoundingClientRect();
const docOffset = focusLayer === 1 ? this.appliedScrollY : 0;
this.rectCache.set(el, { baseTop: r.top + docOffset, left: r.left, width: r.width, height: r.height });

// Executed every rAF BEFORE packing WebGL uniforms (same atomic browser commit!):
const sy = this.scrollHost ? this.scrollHost.scrollTop : 0;
if (this.scrollWorld && sy !== this.appliedScrollY) {
  this.scrollWorld.style.transform = `translate3d(0, ${-sy}px, 0)`;
  this.appliedScrollY = sy;
}
// Screen-space top for focusLayer === 1: `baseTop - this.appliedScrollY` (0 reflows, 0.0px slip).
```
