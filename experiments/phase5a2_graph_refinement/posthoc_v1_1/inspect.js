() => {
  // Frozen Phase 5A2 render-based verifier. Reads computed paint only; never reads a role graph.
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
    if (REPLACED.has(tag) || el.querySelector(":scope > svg")) {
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
      effect: chainEffect(el), issues: [], layers: null, points: points.length};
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
  for (const t of document.querySelectorAll("svg text")) unsupported.push({path: "svg text", tag: "text", reason: "SVG text is not inspected"});
  return {observations, unsupported: unsupported.slice(0, 200), unsupported_total: unsupported.length};
}
