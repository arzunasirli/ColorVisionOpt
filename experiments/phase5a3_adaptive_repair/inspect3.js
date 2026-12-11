() => {
  // Phase 5A3 render-based verifier (Phase 5A2 v1.3 rules plus SVG text and monochrome SVG icons). Reads computed paint only; never reads a role graph.
  const path = el => el === document.body ? "body" :
    path(el.parentElement) + " > :nth-child(" + ([...el.parentElement.children].indexOf(el) + 1) + ")";
  const pth = el => el === document.documentElement ? "html" : path(el);
  const transparent = c => c === "rgba(0, 0, 0, 0)" || c === "transparent";
  const effectOf = st => st.opacity !== "1" || st.filter !== "none" || st.mixBlendMode !== "normal" ||
                         (st.backdropFilter && st.backdropFilter !== "none");
  const chainEffect = el => { for (let n = el; n; n = n.parentElement) if (effectOf(getComputedStyle(n))) return true; return false; };
  const REPLACED = new Set(["img", "canvas", "video", "iframe", "object", "embed", "svg", "picture"]);
  const hasText = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const pseudoPaints = (el, which) => {
    const ps = getComputedStyle(el, which);
    if (ps.content === "none" || ps.content === "normal" || ps.display === "none") return false;
    return !transparent(ps.backgroundColor) || ps.backgroundImage !== "none" || ps.content.replace(/["']/g, "").trim() !== "" ||
           ps.borderTopWidth !== "0px";
  };
  const paints = el => {
    const st = getComputedStyle(el);
    return !transparent(st.backgroundColor) || st.backgroundImage !== "none" || REPLACED.has(el.localName) ||
      st.boxShadow !== "none" || st.outlineStyle !== "none" && st.outlineWidth !== "0px" ||
      ["Top", "Right", "Bottom", "Left"].some(s => st["border" + s + "Width"] !== "0px" && st["border" + s + "Style"] !== "none") ||
      (st.backdropFilter && st.backdropFilter !== "none") || hasText(el) || pseudoPaints(el, "::before") || pseudoPaints(el, "::after");
  };
  const textRects = el => { const out = [];
    for (const n of el.childNodes) { if (n.nodeType !== 3 || !n.textContent.trim()) continue;
      const range = document.createRange(); range.selectNodeContents(n);
      out.push(...[...range.getClientRects()].filter(r => r.width > 0 && r.height > 0)); }
    return out; };
  // v1.1: paint that can actually cover the point (an overlay's own text or box paint only counts where it is drawn).
  const paintsAt = (el, x, y) => {
    const st = getComputedStyle(el), b = el.getBoundingClientRect();
    const inBox = x >= b.left && x <= b.right && y >= b.top && y <= b.bottom;
    if (inBox && (!transparent(st.backgroundColor) || st.backgroundImage !== "none" || REPLACED.has(el.localName) ||
        (st.backdropFilter && st.backdropFilter !== "none") ||
        ["Top", "Right", "Bottom", "Left"].some(s => st["border" + s + "Width"] !== "0px" && st["border" + s + "Style"] !== "none"))) return true;
    if (st.boxShadow !== "none" || (st.outlineStyle !== "none" && st.outlineWidth !== "0px")) return true;
    if (hasText(el) && textRects(el).some(r => x >= r.left - 1 && x <= r.right + 1 && y >= r.top - 1 && y <= r.bottom + 1)) return true;
    return pseudoPaints(el, "::before") || pseudoPaints(el, "::after");
  };
  const visible = el => {
    const st = getComputedStyle(el), box = el.getBoundingClientRect();
    return el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) && st.visibility === "visible" &&
      box.width && box.height && box.bottom > 0 && box.right > 0 && box.top < innerHeight && box.left < innerWidth;
  };
  const ghosts = [...document.querySelectorAll("*")].filter(e => e.namespaceURI === "http://www.w3.org/1999/xhtml" &&
      getComputedStyle(e).pointerEvents === "none" && visible(e) && paints(e));
  const observations = [], unsupported = [];
  for (const el of document.body.querySelectorAll("*")) {
    if (el.namespaceURI !== "http://www.w3.org/1999/xhtml") continue;
    if (!visible(el)) continue;
    const tag = el.localName, st = getComputedStyle(el), box = el.getBoundingClientRect();
    if (REPLACED.has(tag) && tag !== "svg") {
      unsupported.push({path: pth(el), tag, reason: "image, canvas, video or SVG interior is not inspected"});
    }
    let kind = null, points = [], fg = st.color, text = "";
    const formControl = ["input", "textarea", "select"].includes(tag) && (el.value || "").trim();
    if (hasText(el)) {
      kind = "text";
      for (const n of el.childNodes) {
        if (n.nodeType !== 3 || !n.textContent.trim()) continue;
        const range = document.createRange(); range.selectNodeContents(n);
        const rects = [...range.getClientRects()].filter(r => r.width > 0 && r.height > 0);
        for (const r of [rects[0], rects[Math.floor(rects.length / 2)], rects[rects.length - 1]].filter(Boolean))
          points.push([r.x + r.width / 2, r.y + r.height / 2]);
        text += n.textContent.trim().slice(0, 40) + " ";
      }
    } else if (formControl) {
      kind = "text"; points = [[box.x + box.width / 2, box.y + box.height / 2]]; text = "[form control value]";
    } else {
      const which = ["::before", "::after"].find(w => {
        const ps = getComputedStyle(el, w);
        return ps.content !== "none" && ps.content !== "normal" && ps.content.replace(/["']/g, "").trim() !== "" &&
               ps.display !== "none" && transparent(ps.backgroundColor);
      });
      if (which) {
        const ps = getComputedStyle(el, which);
        kind = "glyph"; text = ps.content; fg = ps.color; points = [[box.x + box.width / 2, box.y + box.height / 2]];
        if (ps.color !== st.color) unsupported.push({path: pth(el), tag, reason: "pseudo-element sets its own color"});
      }
    }
    if (!kind) continue;
    points = points.filter(([x, y]) => x >= 0 && y >= 0 && x < innerWidth && y < innerHeight).slice(0, 3);
    const sample = {path: pth(el), tag, classes: [...el.classList], kind, text: text.trim(), fg, font: parseFloat(st.fontSize),
      bold: Number(st.fontWeight) >= 700, box: [box.x, box.y, box.width, box.height].map(v => +v.toFixed(2)),
      effect: chainEffect(el), issues: [], layers: null, points: points.length, property: "color", targets: [pth(el)]};
    if (!points.length) { sample.issues.push("no visible sample point"); observations.push(sample); continue; }
    const signatures = [];
    for (const [x, y] of points) {
      const stack = document.elementsFromPoint(x, y), idx = stack.indexOf(el);
      if (idx < 0) { sample.issues.push("element is not in the hit stack at a sample point"); continue; }
      for (const above of stack.slice(0, idx)) {
        if (el.contains(above) && above !== el) { if (paintsAt(above, x, y)) sample.issues.push("painting descendant above sample point"); continue; }
        if (paintsAt(above, x, y)) sample.issues.push("painting element above the text: " + pth(above));
      }
      for (const g of ghosts) { const r = g.getBoundingClientRect();
        if (g !== el && !el.contains(g) && r.left <= x && x <= r.right && r.top <= y && y <= r.bottom && !stack.includes(g))
          sample.issues.push("pointer-events:none paint at sample point: " + pth(g)); }
      const layers = stack.slice(idx).reverse().map(n => { const s = getComputedStyle(n);
        return {path: pth(n), color: s.backgroundColor, image: s.backgroundImage, effect: chainEffect(n), replaced: REPLACED.has(n.localName)}; });
      signatures.push(JSON.stringify(layers));
      sample.layers = layers;
    }
    if (new Set(signatures).size > 1) sample.issues.push("backdrop differs between sample points");
    sample.issues = [...new Set(sample.issues)];
    observations.push(sample);
  }
  // SVG: text with a solid fill, and single-paint (monochrome) fill-only icons. Everything else is reported.
  const SHAPES = "path,rect,circle,ellipse,polygon,polyline,line,use";
  const solid = v => /^rgba?\(/.test(v);
  const painted = s => { const c = getComputedStyle(s); return (c.fill !== "none" && c.fillOpacity !== "0") || (c.stroke !== "none" && c.strokeWidth !== "0px" && c.strokeOpacity !== "0"); };
  const svgStack = (svg, target, x, y, sample) => {
    const stack = document.elementsFromPoint(x, y);
    let idx = target ? stack.indexOf(target) : stack.findIndex(n => n === svg || svg.contains(n));
    if (idx < 0) { sample.issues.push("SVG paint is not in the hit stack at the sample point"); return null; }
    for (const above of stack.slice(0, idx)) if (paintsAt(above, x, y) || (above.namespaceURI !== "http://www.w3.org/1999/xhtml" && painted(above)))
      sample.issues.push("painting element above the SVG paint: " + pth(above));
    const root = stack.indexOf(svg);
    if (root < 0) { sample.issues.push("SVG root is not in the hit stack"); return null; }
    for (const inner of stack.slice(idx + 1, root)) if (painted(inner) && target) sample.issues.push("SVG shape beneath SVG text");
    return stack.slice(root).reverse().map(n => { const st = getComputedStyle(n);
      return {path: pth(n), color: st.backgroundColor, image: st.backgroundImage, effect: chainEffect(n), replaced: n !== svg && REPLACED.has(n.localName)}; });
  };
  for (const svg of document.querySelectorAll("svg")) {
    if (svg.parentElement && svg.parentElement.closest("svg")) continue;
    const b = svg.getBoundingClientRect(), sst = getComputedStyle(svg);
    if (!b.width || !b.height || b.bottom <= 0 || b.right <= 0 || b.top >= innerHeight || b.left >= innerWidth || sst.visibility !== "visible" || sst.display === "none") continue;
    const common = [];
    if (svg.querySelector("image,foreignObject,linearGradient,radialGradient,pattern,filter,mask,clipPath")) common.push("SVG gradient, pattern, filter, mask, clip or embedded content");
    const texts = [...svg.querySelectorAll("text")].filter(t => t.textContent.trim());
    const shapes = [...svg.querySelectorAll(SHAPES)].filter(painted);
    const base = el => ({path: pth(el), tag: el.localName, classes: [...el.classList], fg: getComputedStyle(el).fill, effect: chainEffect(el),
                         issues: [...common], layers: null, points: 1, property: "fill"});
    if (texts.length) {
      for (const t of texts) {
        const c = getComputedStyle(t), r = t.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
        const sample = {...base(t), kind: "svg-text", text: t.textContent.trim().slice(0, 40), font: parseFloat(c.fontSize),
                        bold: Number(c.fontWeight) >= 700, box: [r.x, r.y, r.width, r.height].map(v => +v.toFixed(2)), targets: [pth(t)]};
        if (!solid(c.fill)) sample.issues.push("non-solid SVG text fill");
        if (c.stroke !== "none") sample.issues.push("stroked SVG text");
        if (c.fillOpacity !== "1") sample.issues.push("SVG fill-opacity");
        if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) sample.issues.push("no visible sample point");
        else sample.layers = svgStack(svg, t, x, y, sample);
        sample.issues = [...new Set(sample.issues)];
        observations.push(sample);
      }
      if (shapes.length) unsupported.push({path: pth(svg), tag: "svg", reason: "SVG graphic shapes next to SVG text are not inspected"});
      continue;
    }
    if (!shapes.length) continue;
    const fills = new Set(shapes.map(s => getComputedStyle(s).fill)), strokes = shapes.some(s => getComputedStyle(s).stroke !== "none");
    if (fills.size !== 1 || strokes || shapes.some(s => getComputedStyle(s).fillOpacity !== "1")) {
      unsupported.push({path: pth(svg), tag: "svg", reason: "multi-paint, stroked or translucent SVG graphic (chart or illustration)"}); continue;
    }
    const x = b.x + b.width / 2, y = b.y + b.height / 2;
    const sample = {...base(shapes[0]), path: pth(shapes[0]), tag: "svg", classes: [...svg.classList], kind: "svg-icon", text: "[svg icon]",
                    font: 0, bold: false, box: [b.x, b.y, b.width, b.height].map(v => +v.toFixed(2)), targets: shapes.map(pth),
                    effect: chainEffect(svg) || shapes.some(chainEffect)};
    if (!solid(sample.fg)) sample.issues.push("non-solid SVG icon fill");
    sample.layers = svgStack(svg, null, x, y, sample);
    sample.issues = [...new Set(sample.issues)];
    observations.push(sample);
  }
  return {observations, unsupported: unsupported.slice(0, 200), unsupported_total: unsupported.length, scroll_y: scrollY, viewport: [innerWidth, innerHeight]};
}
