(() => {
  const MAX_FONT_SIZES = 6;
  const MAX_RADII = 2;
  const BANNED_RE = /\b(lorem ipsum|seamless|unlock the power|supercharge your|elevate your)\b|赋能|全链路|闭环/i;

  const win = typeof window !== "undefined" ? window : globalThis;
  const doc = win.document;
  if (!doc || !doc.body) {
    return { pass: false, error: "No DOM document.body available", violations: ["no_dom"] };
  }

  const cs = (el) => win.getComputedStyle(el);
  const isVisible = (el) => {
    const s = cs(el);
    if (s.display === "none" || s.visibility === "hidden" || parseFloat(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect ? el.getBoundingClientRect() : { width: 1, height: 1 };
    return r.width > 0 && r.height > 0;
  };
  const hasVisibleBox = (s) => {
    const bw = parseFloat(s.borderTopWidth) || parseFloat(s.borderLeftWidth) || parseFloat(s.borderRightWidth) || parseFloat(s.borderBottomWidth) || 0;
    const borderVisible = bw > 0 && s.borderStyle !== "none" && s.borderColor !== "transparent" && s.borderColor !== "rgba(0, 0, 0, 0)";
    const shadowVisible = s.boxShadow && s.boxShadow !== "none";
    const bgVisible = s.backgroundColor && s.backgroundColor !== "transparent" && s.backgroundColor !== "rgba(0, 0, 0, 0)";
    return borderVisible || shadowVisible || bgVisible;
  };
  const labelFor = (el) => {
    const tag = (el.tagName || "el").toLowerCase();
    const id = el.id ? `#${el.id}` : "";
    const cls = typeof el.className === "string" && el.className.trim()
      ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".")
      : "";
    return `${tag}${id}${cls}`;
  };

  const width = win.innerWidth || doc.documentElement.clientWidth || 0;
  const scrollWidth = doc.documentElement ? doc.documentElement.scrollWidth : 0;
  const horizontalOverflow = width > 0 && scrollWidth > width + 1;

  const fontSizes = new Set();
  const radii = new Set();
  const boxedSamples = [];
  const undersized = [];
  let transitionAllCount = 0;
  let idleAnimationCount = 0;

  const interactiveSel = new Set(["A", "BUTTON", "INPUT", "SELECT", "TEXTAREA"]);
  const elements = Array.from(doc.body.querySelectorAll("*"));

  for (const el of elements) {
    if (!isVisible(el)) continue;
    const s = cs(el);

    if ((el.innerText || el.textContent || "").trim()) {
      const fs = Math.round(parseFloat(s.fontSize) * 10) / 10;
      if (!Number.isNaN(fs) && fs > 0) fontSizes.add(`${fs}px`);
    }

    const rTop = parseFloat(s.borderTopLeftRadius) || 0;
    if (rTop > 0) radii.add(`${Math.round(rTop * 10) / 10}px`);

    if (hasVisibleBox(s) && el.parentElement && el.parentElement !== doc.body) {
      let p = el.parentElement;
      while (p && p !== doc.body) {
        if (hasVisibleBox(cs(p))) {
          if (boxedSamples.length < 8) boxedSamples.push(`${labelFor(p)} > ${labelFor(el)}`);
          break;
        }
        p = p.parentElement;
      }
    }

    if (String(s.transitionProperty || "").split(",").some((t) => t.trim() === "all")) {
      transitionAllCount += 1;
    }
    if (s.animationIterationCount === "infinite" && !String(el.getAttribute("aria-busy") || "").includes("true")) {
      idleAnimationCount += 1;
    }

    const isInteractive = interactiveSel.has(el.tagName) || el.getAttribute("role") === "button" || el.tabIndex >= 0;
    if (isInteractive && el.getBoundingClientRect) {
      const rect = el.getBoundingClientRect();
      const minTarget = width <= 480 ? 44 : 24;
      if (rect.width < minTarget || rect.height < minTarget) {
        if (undersized.length < 8) undersized.push(`${labelFor(el)} (${Math.round(rect.width)}x${Math.round(rect.height)})`);
      }
    }
  }

  let hasReducedMotionRule = false;
  try {
    for (const sheet of Array.from(doc.styleSheets || [])) {
      try {
        for (const rule of Array.from(sheet.cssRules || [])) {
          if (rule.media && String(rule.media.mediaText || "").includes("prefers-reduced-motion")) {
            hasReducedMotionRule = true;
            break;
          }
        }
      } catch (_) {}
      if (hasReducedMotionRule) break;
    }
  } catch (_) {}

  const bodyText = doc.body.innerText || doc.body.textContent || "";
  const bannedCopyMatches = [];
  const m = bodyText.match(new RegExp(BANNED_RE.source, "gi"));
  if (m) bannedCopyMatches.push(...Array.from(new Set(m)).slice(0, 8));

  const tablesMissingTabularNums = Array.from(doc.querySelectorAll("table")).filter((tbl) => {
    const td = tbl.querySelector("td");
    return td && !String(cs(td).fontVariantNumeric || "").includes("tabular-nums");
  }).length;

  const violations = [];
  if (horizontalOverflow) violations.push(`horizontal_overflow:${scrollWidth}>${width}`);
  if (fontSizes.size > MAX_FONT_SIZES) violations.push(`font_sizes:${fontSizes.size}>${MAX_FONT_SIZES}`);
  if (radii.size > MAX_RADII) violations.push(`radii:${radii.size}>${MAX_RADII}`);
  if (boxedSamples.length > 0) violations.push(`boxed_in_boxed:${boxedSamples.length}`);
  if (transitionAllCount > 0) violations.push(`transition_all:${transitionAllCount}`);
  if (undersized.length > 0) violations.push(`undersized_touch_targets:${undersized.length}`);
  if (bannedCopyMatches.length > 0) violations.push(`banned_copy:${bannedCopyMatches.join(",")}`);
  if (tablesMissingTabularNums > 0) violations.push(`tables_missing_tabular_nums:${tablesMissingTabularNums}`);

  return {
    pass: violations.length === 0,
    violations,
    viewport: { width, scrollWidth, horizontalOverflow },
    scaleClosure: { fontSizeCount: fontSizes.size, distinctFontSizes: Array.from(fontSizes), radiusCount: radii.size, distinctRadii: Array.from(radii) },
    containers: { boxedInBoxedCount: boxedSamples.length, sampleSelectors: boxedSamples },
    motion: { transitionAllCount, idleAnimationCount, hasReducedMotionRule },
    touchAndFocus: { undersizedTouchTargetsCount: undersized.length, sampleUndersized: undersized },
    contentAndTables: { bannedCopyMatches, tablesMissingTabularNums },
  };
})();
