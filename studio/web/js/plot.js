// Minimal SVG plotting: interactive scatter (zoom, pan, hover, select), log-scale line chart, dot plot.
import { esc, tooltip } from "./util.js";

const NS = "http://www.w3.org/2000/svg";
export const SERIES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"];

function niceTicks(a, b, n = 6) {
  if (!(b > a)) return [a];
  const step0 = (b - a) / n;
  const p = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= step0);
  const out = [];
  for (let v = Math.ceil(a / step) * step; v <= b + step * 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}
const tickFmt = (v) => (Math.abs(v) >= 1000 ? v.toLocaleString("en-US") : String(+v.toPrecision(6)));

export function shapePath(shape, x, y, s = 4.5) {
  switch (shape) {
    case "diamond": return `M${x},${y - s * 1.3}L${x + s * 1.3},${y}L${x},${y + s * 1.3}L${x - s * 1.3},${y}Z`;
    case "triangle": return `M${x},${y - s * 1.3}L${x + s * 1.2},${y + s * 0.9}L${x - s * 1.2},${y + s * 0.9}Z`;
    case "square": return `M${x - s},${y - s}h${2 * s}v${2 * s}h${-2 * s}Z`;
    default: return `M${x - s},${y}a${s},${s} 0 1,0 ${2 * s},0a${s},${s} 0 1,0 ${-2 * s},0`;
  }
}

export function legendHTML(items) {
  return `<div class="legend">${items
    .map((i) => `<span><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="${shapePath(i.shape, 7, 7, 4.5)}" fill="${i.color}" stroke="#fff" stroke-width="1"/></svg>${esc(i.label)}</span>`)
    .join("")}</div>`;
}

/**
 * Interactive scatter.
 * series: [{id, label, color, shape, size, opacity, points: [{x, y, ...}]}]
 * opts: {xLabel, yLabel, xBetter, yBetter, tip(point, series), onSelect(point, series), selected}
 */
export function scatter(host, series, opts) {
  const W = 760, H = 470, m = { l: 74, r: 18, t: 16, b: 52 };
  const pw = W - m.l - m.r, ph = H - m.t - m.b;
  const all = series.flatMap((s) => s.points);
  const ext = (k) => {
    if (!all.length) return [0, 1];
    let lo = Math.min(...all.map((p) => p[k])), hi = Math.max(...all.map((p) => p[k]));
    if (lo === hi) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.05;
    return [lo - pad, hi + pad];
  };
  const home = { x: ext("x"), y: ext("y") };
  let dom = { x: [...home.x], y: [...home.y] };
  let selected = opts.selected ?? null;
  let cur = null;                       // keyboard focus: {p, s}
  const MIN_SPAN = 0.02;                // zoom-in limit: 2% of the full extent (50x)
  const clampAxis = ([lo, hi], [h0, h1]) => {
    const full = h1 - h0;
    const span = Math.min(Math.max(hi - lo, full * MIN_SPAN), full);   // never wider than the data extent
    let a = (lo + hi) / 2 - span / 2;
    a = Math.min(Math.max(a, h0), h1 - span);                          // never panned off the data extent
    return [a, a + span];
  };
  const clamp = (d) => ({ x: clampAxis(d.x, home.x), y: clampAxis(d.y, home.y) });

  host.innerHTML = "";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Scatter plot of ${opts.yLabel} against ${opts.xLabel}`);
  svg.setAttribute("tabindex", "0");
  host.appendChild(svg);
  const live = document.createElement("div");
  live.className = "sr-only";
  live.setAttribute("role", "status");
  live.setAttribute("aria-live", "polite");
  host.appendChild(live);

  const sx = (v) => m.l + ((v - dom.x[0]) / (dom.x[1] - dom.x[0])) * pw;
  const sy = (v) => m.t + ph - ((v - dom.y[0]) / (dom.y[1] - dom.y[0])) * ph;
  const ix = (px) => dom.x[0] + ((px - m.l) / pw) * (dom.x[1] - dom.x[0]);
  const iy = (py) => dom.y[0] + ((m.t + ph - py) / ph) * (dom.y[1] - dom.y[0]);

  function draw() {
    const xt = niceTicks(...dom.x), yt = niceTicks(...dom.y);
    let g = `<defs><clipPath id="clip"><rect x="${m.l}" y="${m.t}" width="${pw}" height="${ph}"/></clipPath></defs>`;
    g += `<g class="grid">${xt.map((t) => `<line x1="${sx(t)}" x2="${sx(t)}" y1="${m.t}" y2="${m.t + ph}"/>`).join("")}${yt.map((t) => `<line x1="${m.l}" x2="${m.l + pw}" y1="${sy(t)}" y2="${sy(t)}"/>`).join("")}</g>`;
    g += `<rect class="frame" x="${m.l}" y="${m.t}" width="${pw}" height="${ph}"/>`;
    g += `<g class="axis">${xt.map((t) => `<text x="${sx(t)}" y="${m.t + ph + 16}" text-anchor="middle">${tickFmt(t)}</text>`).join("")}${yt.map((t) => `<text x="${m.l - 8}" y="${sy(t) + 4}" text-anchor="end">${tickFmt(t)}</text>`).join("")}</g>`;
    g += `<text class="axis-title" x="${m.l + pw / 2}" y="${H - 12}" text-anchor="middle">${esc(opts.xLabel)}${opts.xBetter ? ` — ${esc(opts.xBetter)}` : ""}</text>`;
    g += `<text class="axis-title" transform="translate(16 ${m.t + ph / 2}) rotate(-90)" text-anchor="middle">${esc(opts.yLabel)}${opts.yBetter ? ` — ${esc(opts.yBetter)}` : ""}</text>`;
    g += `<g clip-path="url(#clip)">`;
    for (const s of series) {
      const d = s.points.map((p) => shapePath(s.shape, sx(p.x), sy(p.y), s.size ?? 4.5)).join("");
      g += `<path d="${d}" fill="${s.color}" fill-opacity="${s.opacity ?? 0.9}" stroke="#fff" stroke-width="1" data-series="${esc(s.id)}"/>`;
    }
    if (selected) g += `<circle class="sel" cx="${sx(selected.x)}" cy="${sy(selected.y)}" r="9"/>`;
    if (cur) g += `<circle class="focus-ring" cx="${sx(cur.p.x)}" cy="${sy(cur.p.y)}" r="12"/>`;
    g += `</g>`;
    svg.innerHTML = g;
  }

  function nearest(evt) {
    const r = svg.getBoundingClientRect();
    const px = ((evt.clientX - r.left) / r.width) * W, py = ((evt.clientY - r.top) / r.height) * H;
    let best = null, bd = 12 ** 2;
    for (let si = series.length - 1; si >= 0; si--) {
      for (const p of series[si].points) {
        const d = (sx(p.x) - px) ** 2 + (sy(p.y) - py) ** 2;
        if (d < bd) { bd = d; best = { p, s: series[si] }; }
      }
    }
    return { best, px, py };
  }

  let drag = null;
  svg.addEventListener("pointerdown", (e) => {
    svg.setPointerCapture(e.pointerId);
    drag = { x: e.clientX, y: e.clientY, dom: structuredClone(dom), moved: false };
  });
  svg.addEventListener("pointermove", (e) => {
    if (drag) {
      const r = svg.getBoundingClientRect();
      const dx = ((e.clientX - drag.x) / r.width) * W, dy = ((e.clientY - drag.y) / r.height) * H;
      if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
      if (drag.moved) {
        const kx = (drag.dom.x[1] - drag.dom.x[0]) / pw, ky = (drag.dom.y[1] - drag.dom.y[0]) / ph;
        dom = clamp({ x: [drag.dom.x[0] - dx * kx, drag.dom.x[1] - dx * kx], y: [drag.dom.y[0] + dy * ky, drag.dom.y[1] + dy * ky] });
        tooltip.hide();
        draw();
        return;
      }
    }
    const { best } = nearest(e);
    if (best) tooltip.show(opts.tip(best.p, best.s), e.clientX, e.clientY);
    else tooltip.hide();
  });
  svg.addEventListener("pointerup", (e) => {
    const wasDrag = drag?.moved;
    drag = null;
    if (wasDrag) return;
    const { best } = nearest(e);
    if (best) {
      selected = best.p;
      draw();
      opts.onSelect?.(best.p, best.s);
    }
  });
  svg.addEventListener("pointerleave", () => tooltip.hide());
  svg.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = svg.getBoundingClientRect();
    zoomAt(e.deltaY < 0 ? 0.8 : 1.25, ((e.clientX - r.left) / r.width) * W, ((e.clientY - r.top) / r.height) * H);
  }, { passive: false });
  svg.addEventListener("dblclick", () => api.reset());

  function zoomAt(f, px = m.l + pw / 2, py = m.t + ph / 2) {
    const cx = ix(px), cy = iy(py);
    dom = clamp({ x: [cx - (cx - dom.x[0]) * f, cx + (dom.x[1] - cx) * f], y: [cy - (cy - dom.y[0]) * f, cy + (dom.y[1] - cy) * f] });
    draw();
  }

  // ---- keyboard: arrows walk the points in order along an axis, Enter inspects, +/- zoom, 0 resets
  const plain = (html) => html.replace(/<br\s*\/?>/g, ", ").replace(/<[^>]+>/g, "");
  function focusPoint(next) {
    cur = next;
    const inX = cur.p.x >= dom.x[0] && cur.p.x <= dom.x[1], inY = cur.p.y >= dom.y[0] && cur.p.y <= dom.y[1];
    if (!inX || !inY) {
      const hx = (dom.x[1] - dom.x[0]) / 2, hy = (dom.y[1] - dom.y[0]) / 2;
      dom = clamp({ x: [cur.p.x - hx, cur.p.x + hx], y: [cur.p.y - hy, cur.p.y + hy] });
    }
    draw();
    live.textContent = plain(opts.tip(cur.p, cur.s));
  }
  svg.addEventListener("keydown", (e) => {
    const all = series.flatMap((s) => s.points.map((p) => ({ p, s })));
    const axis = { ArrowRight: ["x", 1], ArrowLeft: ["x", -1], ArrowUp: ["y", 1], ArrowDown: ["y", -1] }[e.key];
    if (axis && all.length) {
      e.preventDefault();
      const [k, dir] = axis, o = k === "x" ? "y" : "x";
      all.sort((a, b) => a.p[k] - b.p[k] || a.p[o] - b.p[o]);
      const i = cur ? all.findIndex((q) => q.p === cur.p) : -1;
      focusPoint(all[i < 0 ? (dir > 0 ? 0 : all.length - 1) : (i + dir + all.length) % all.length]);
    } else if ((e.key === "Enter" || e.key === " ") && cur) {
      e.preventDefault();
      selected = cur.p;
      draw();
      opts.onSelect?.(cur.p, cur.s);
    } else if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomAt(0.8); }
    else if (e.key === "-") { e.preventDefault(); zoomAt(1.25); }
    else if (e.key === "0" || e.key === "Escape") { e.preventDefault(); cur = null; api.reset(); }
  });

  const api = {
    reset() { dom = { x: [...home.x], y: [...home.y] }; draw(); },
    focused: () => cur?.p ?? null,
    zoom(f) { zoomAt(f); },
    select(p) { selected = p; draw(); },
    domain: () => structuredClone(dom),
    // client coordinates of a data point (used by keyboard-free automation and tests)
    screenPoint(x, y) {
      const r = svg.getBoundingClientRect();
      return { x: r.left + (sx(x) / W) * r.width, y: r.top + (sy(y) / H) * r.height };
    },
  };
  draw();
  return api;
}

/** Line chart with optional log y. series: [{label, color, shape, points:[{x, y, tip}]}] */
export function lineChart(host, series, { xLabel, yLabel, logY = false, xTicks }) {
  const W = 720, H = 340, m = { l: 64, r: 160, t: 14, b: 46 };
  const pw = W - m.l - m.r, ph = H - m.t - m.b;
  const xs = xTicks ?? [...new Set(series.flatMap((s) => s.points.map((p) => p.x)))].sort((a, b) => a - b);
  const ty = (v) => (logY ? Math.log10(v) : v);
  const ys = series.flatMap((s) => s.points.map((p) => ty(p.y)));
  let y0 = Math.min(...ys), y1 = Math.max(...ys);
  if (logY) { y0 = Math.floor(y0); y1 = Math.ceil(y1); } else { y0 = Math.min(0, y0); y1 *= 1.08; }
  const sx = (v) => m.l + (xs.indexOf(v) / Math.max(1, xs.length - 1)) * pw;
  const sy = (v) => m.t + ph - ((ty(v) - y0) / (y1 - y0)) * ph;
  const yt = logY ? Array.from({ length: y1 - y0 + 1 }, (_, i) => 10 ** (y0 + i)) : niceTicks(y0, y1, 5);
  let g = `<g class="grid">${yt.map((t) => `<line x1="${m.l}" x2="${m.l + pw}" y1="${sy(t)}" y2="${sy(t)}"/>`).join("")}</g>`;
  g += `<g class="axis">${yt.map((t) => `<text x="${m.l - 8}" y="${sy(t) + 4}" text-anchor="end">${logY ? (t >= 1 ? t : t.toPrecision(1)) : tickFmt(t)}</text>`).join("")}${xs.map((x) => `<text x="${sx(x)}" y="${m.t + ph + 18}" text-anchor="middle">${x}</text>`).join("")}</g>`;
  g += `<text class="axis-title" x="${m.l + pw / 2}" y="${H - 8}" text-anchor="middle">${esc(xLabel)}</text>`;
  g += `<text class="axis-title" transform="translate(14 ${m.t + ph / 2}) rotate(-90)" text-anchor="middle">${esc(yLabel)}</text>`;
  const pts = [];
  const labels = [];
  for (const s of series) {
    g += `<path d="${s.points.map((p, i) => `${i ? "L" : "M"}${sx(p.x)},${sy(p.y)}`).join("")}" fill="none" stroke="${s.color}" stroke-width="2"/>`;
    for (const p of s.points) {
      g += `<path d="${shapePath(s.shape, sx(p.x), sy(p.y), 4.5)}" fill="${s.color}" stroke="#fff" stroke-width="1.5"/>`;
      pts.push({ x: sx(p.x), y: sy(p.y), tip: p.tip });
    }
    const last = s.points[s.points.length - 1];
    labels.push({ x: sx(last.x) + 10, y: sy(last.y) + 4, text: s.label });
  }
  // direct labels: keep at least 15 px apart vertically
  labels.sort((a, b) => a.y - b.y);
  for (let i = 1; i < labels.length; i++) labels[i].y = Math.max(labels[i].y, labels[i - 1].y + 15);
  for (const l of labels) g += `<text class="series-label" x="${l.x}" y="${l.y}">${esc(l.text)}</text>`;
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(yLabel)} by ${esc(xLabel)}">${g}</svg>`;
  hoverPoints(host.querySelector("svg"), pts, W, H);
}

/** Dot plot: rows are categories, x is a shared numeric scale. series: [{label, color, shape, values:{row: {v, tip}}}] */
export function dotPlot(host, rows, series, { xLabel, x0 = null, x1 = null, refLine = null }) {
  const W = 720, rowH = 30, m = { l: 128, r: 20, t: 10, b: 44 };
  const H = m.t + m.b + rows.length * rowH, pw = W - m.l - m.r;
  const vals = series.flatMap((s) => Object.values(s.values).map((d) => d.v)).filter((v) => v != null);
  const lo = x0 ?? Math.min(0, ...vals), hi = x1 ?? Math.max(...vals) * 1.05;
  const sx = (v) => m.l + ((v - lo) / (hi - lo)) * pw;
  const xt = niceTicks(lo, hi, 6);
  let g = `<g class="grid">${xt.map((t) => `<line x1="${sx(t)}" x2="${sx(t)}" y1="${m.t}" y2="${H - m.b}"/>`).join("")}</g>`;
  if (refLine !== null) g += `<line x1="${sx(refLine)}" x2="${sx(refLine)}" y1="${m.t}" y2="${H - m.b}" stroke="var(--ink-3)" stroke-dasharray="3 3"/>`;
  g += `<g class="axis">${xt.map((t) => `<text x="${sx(t)}" y="${H - m.b + 16}" text-anchor="middle">${tickFmt(t)}</text>`).join("")}${rows.map((r, i) => `<text x="${m.l - 10}" y="${m.t + i * rowH + rowH / 2 + 4}" text-anchor="end" fill="var(--ink-2)">${esc(r.label)}</text>`).join("")}</g>`;
  g += `<text class="axis-title" x="${m.l + pw / 2}" y="${H - 8}" text-anchor="middle">${esc(xLabel)}</text>`;
  const pts = [];
  rows.forEach((r, i) => {
    const y = m.t + i * rowH + rowH / 2;
    g += `<line x1="${m.l}" x2="${m.l + pw}" y1="${y}" y2="${y}" stroke="#f0efea"/>`;
    for (const s of series) {
      const d = s.values[r.key];
      if (!d || d.v == null) continue;
      g += `<path d="${shapePath(s.shape, sx(d.v), y, 5)}" fill="${s.color}" stroke="#fff" stroke-width="1.5"/>`;
      pts.push({ x: sx(d.v), y, tip: d.tip });
    }
  });
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(xLabel)} by category">${g}</svg>`;
  hoverPoints(host.querySelector("svg"), pts, W, H);
}

function hoverPoints(svg, pts, W, H) {
  svg.addEventListener("pointermove", (e) => {
    const r = svg.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W, py = ((e.clientY - r.top) / r.height) * H;
    let best = null, bd = 14 ** 2;
    for (const p of pts) {
      const d = (p.x - px) ** 2 + (p.y - py) ** 2;
      if (d < bd) { bd = d; best = p; }
    }
    if (best) tooltip.show(best.tip, e.clientX, e.clientY);
    else tooltip.hide();
  });
  svg.addEventListener("pointerleave", () => tooltip.hide());
}
