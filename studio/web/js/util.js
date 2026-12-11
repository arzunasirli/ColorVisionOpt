// Shared helpers: data access, formatting, small HTML builders.
// Data access is the single boundary to replace when a Python backend is added later.

export class DataError extends Error {}

const cache = new Map();
export async function getJSON(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(path).then((r) => {
      if (!r.ok) throw new DataError(`Could not load ${path} (HTTP ${r.status}).`);
      return r.json();
    }));
  }
  try {
    return await cache.get(path);
  } catch (e) {
    cache.delete(path);
    throw e instanceof DataError ? e : new DataError(`Could not load ${path}: ${e.message}`);
  }
}

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export function fmt(x, d = 2) {
  if (x === null || x === undefined || Number.isNaN(Number(x))) return "—";
  return Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
}
export const int = (x) => (x === null || x === undefined ? "—" : Number(x).toLocaleString("en-US"));
export const pct = (x, d = 1) => (x === null || x === undefined ? "—" : `${x > 0 ? "+" : ""}${fmt(x, d)}%`);

export const THEMES = { flatly: "Flatly", darkly: "Darkly", lux: "Lux" };
export const SEL_LABEL = {
  original: "Original",
  minimum_deviation: "Minimum deviation",
  maximum_separation: "Maximum separation",
  minimum_power: "Minimum modeled power",
  balanced: "Balanced",
};
export const VISION_LABEL = { normal: "Normal vision", protanopia: "Protan", deuteranopia: "Deutan", tritanopia: "Tritan" };
export const ROLE_LABEL = (r) => r.replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase());

export function instanceLabel(id) {
  const [t, k] = id.split("-");
  return `${THEMES[t] ?? t}, K = ${k}`;
}

export const precomputed = (what = "Precomputed") => `<span class="precomputed" title="Loaded from stored, accepted research artifacts">${esc(what)}</span>`;
export const notice = (html, kind = "") => `<div class="notice ${kind}">${html}</div>`;
export const errorBox = (msg) => notice(`<strong>Data unavailable.</strong> ${esc(msg)}`, "error");
export const sw = (hex, title = hex) => `<span class="sw" style="background:${esc(hex)}" title="${esc(title)}"></span>`;

export function tag(text, kind) {
  return `<span class="tag ${kind}">${esc(text)}</span>`;
}
export function statusTag(text) {
  const t = String(text).toLowerCase();
  if (/not certified|counterexample|uncertified|partial|not attempted|infeasible/.test(t)) return tag(text, t.includes("not attempted") ? "" : "warn");
  if (/certified|complete|proven|optimal|equal/.test(t)) return tag(text, "good");
  return tag(text, "");
}

// Segmented control. options: [{value, label, disabled, title}]
export function seg(name, options, value, ariaLabel) {
  return `<div class="seg" role="group" aria-label="${esc(ariaLabel ?? name)}" data-seg="${esc(name)}">${options
    .map((o) => `<button type="button" data-value="${esc(o.value)}" aria-pressed="${o.value === value}"${o.disabled ? " disabled" : ""}${o.title ? ` title="${esc(o.title)}"` : ""}>${esc(o.label)}</button>`)
    .join("")}</div>`;
}

// Table. cols: [{key, label, num, render(row)}]
export function table(cols, rows, cls = "", rowAttrs = null) {
  const head = cols.map((c) => `<th${c.num ? ' class="num"' : ""} scope="col">${c.label}</th>`).join("");
  const body = rows
    .map((r) => `<tr${rowAttrs ? ` ${rowAttrs(r)}` : ""}>${cols.map((c) => `<td${c.num ? ' class="num"' : ""}>${c.render ? c.render(r) : esc(r[c.key])}</td>`).join("")}</tr>`)
    .join("");
  return `<div class="table-wrap ${cls}"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

export const tooltip = {
  el: null,
  show(html, x, y) {
    this.el ??= document.getElementById("tooltip");
    this.el.innerHTML = html;
    this.el.hidden = false;
    const r = this.el.getBoundingClientRect();
    const left = Math.min(x + 14, window.innerWidth - r.width - 8);
    const top = y + 14 + r.height > window.innerHeight ? y - r.height - 10 : y + 14;
    this.el.style.left = `${Math.max(8, left)}px`;
    this.el.style.top = `${Math.max(8, top)}px`;
  },
  hide() {
    if (this.el) this.el.hidden = true;
  },
};

export function source(path) {
  return `<p class="muted small">Source: <code>${esc(path)}</code></p>`;
}
