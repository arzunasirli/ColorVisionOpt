import { getJSON, esc, fmt, int, pct, precomputed, notice, errorBox, seg, table, sw, THEMES, SEL_LABEL, VISION_LABEL, ROLE_LABEL } from "../util.js";
import { go } from "../app.js";

const OPT = ["minimum_deviation", "maximum_separation", "minimum_power", "balanced"];
const VIS = ["normal", "protanopia", "deuteranopia", "tritanopia"];

export default async function compare(host, params) {
  const data = await getJSON("data/palettes.json");
  const theme = params.get("theme") ?? "flatly";
  const k = params.get("k") ?? "8";
  const sel = params.get("palette") ?? "balanced";
  const vision = params.get("vision") ?? "normal";
  const id = `${theme}-${k}`;
  const inst = data.instances[id];
  const state = { theme, k, palette: sel, vision };
  const set = (patch) => go("compare", { ...state, ...patch });

  if (!inst || !OPT.includes(sel) || !VIS.includes(vision)) {
    host.innerHTML = `<header class="page"><h1>Comparison</h1></header>${errorBox(`No stored palette for theme "${theme}", K = ${k}, palette "${sel}", view "${vision}".`)}
      <p><a href="#/compare">Show the default comparison</a></p>`;
    return;
  }
  const o = inst.selections.original, s = inst.selections[sel];

  const fig = (p, label) => {
    const v = p.views[vision];
    if (!v) return `<figure class="render">${notice(`No stored render for the ${esc(VISION_LABEL[vision])} view of this palette.`)}</figure>`;
    return `<figure class="render"><img src="${esc(v.path)}" alt="${esc(label)} dashboard, ${esc(VISION_LABEL[vision])}${vision === "normal" ? "" : " (simulated)"}" loading="lazy" width="960" height="540" data-sha256="${esc(v.sha256)}">
      <figcaption><span><strong>${esc(label)}</strong> · ${esc(VISION_LABEL[vision])}${vision === "normal" ? "" : " (simulated)"}</span><span class="mono" title="SHA-256 of the stored render">${esc(v.sha256.slice(0, 12))}</span></figcaption></figure>`;
  };

  const rows = [
    ["Worst-case separation", "ΔE00", (p) => fmt(p.separation_dE00, 2)],
    ...VIS.map((v) => [`  minimum, ${VISION_LABEL[v].toLowerCase()}${v === "normal" ? "" : " (simulated)"}`, "ΔE00", (p) => fmt(p.scenario_minima_dE00[v], 2)]),
    ["Limiting pair / scenario", "", (p) => `<span class="mono">${esc(p.worst_edge)}</span> / ${esc(VISION_LABEL[p.worst_scenario] ?? p.worst_scenario)}`],
    ["Fidelity deviation", "weighted ΔE00", (p) => fmt(p.fidelity_dE00, 2)],
    ["Modeled power, encoded objective", "µW/pixel", (p) => fmt(p.power_encoded_uW, 4)],
    ["Modeled power, unrounded area approximation", "µW/pixel", (p) => fmt(p.power_area_uW, 4)],
    ["Modeled power, full render", "µW/pixel", (p) => fmt(p.power_full_uW, 4)],
    ["Full-render change from original", "%", (p) => pct(p.power_change_pct, 2)],
    ["Failed annotated contrast contexts", "of 8", (p) => int(p.wcag_failures)],
    ["Critical-floor failures", "count", (p) => int(p.critical_failures)],
    ["Encoded vector (rank, fidelity, power)", "integers", (p) => `<span class="mono">(${p.encoded.map(int).join(", ")})</span>`],
    ["Selection basis", "", (p) => esc(p.basis)],
    ["Certification", "", (p) => esc(p.certification)],
  ];

  host.innerHTML = `
  <header class="page">
    <h1>Comparison ${precomputed("Precomputed renders")}</h1>
    <p class="lede">Stored 960 × 540 renders of each dashboard with its original and optimized palettes, under normal vision and three simulated
      color-vision deficiencies. Nothing here is re-rendered or re-optimized; to compare your own interface, use <a href="#/optimization">Optimization</a>.</p>
  </header>
  <div class="controls">
    <div class="control"><span>Theme</span>${seg("theme", Object.entries(THEMES).map(([v, l]) => ({ value: v, label: l })), theme)}</div>
    <div class="control"><span>Candidates per role</span>${seg("k", [{ value: "8", label: "K = 8" }, { value: "16", label: "K = 16" }], k)}</div>
    <div class="control"><span>Optimized palette</span>${seg("palette", OPT.map((v) => ({ value: v, label: SEL_LABEL[v] })), sel)}</div>
    <div class="control"><span>Vision</span>${seg("vision", VIS.map((v) => ({ value: v, label: VISION_LABEL[v] })), vision)}</div>
  </div>
  <div class="grid-2">${fig(o, "Original")}${fig(s, SEL_LABEL[sel])}</div>
  ${notice(`${esc(data.simulation_notice)} The original render is shared by K = 8 and K = 16. Power is the historical HTC Nexus One PowerTutor model at brightness 255, not a measurement.`)}

  <h2>Metrics: original versus ${esc(SEL_LABEL[sel].toLowerCase())}</h2>
  ${table([
    { label: "Metric", render: (r) => esc(r[0]) },
    { label: "Unit", render: (r) => `<span class="muted">${esc(r[1])}</span>` },
    { label: "Original", num: true, render: (r) => r[2](o) },
    { label: esc(SEL_LABEL[sel]), num: true, render: (r) => r[2](s) },
  ], rows)}

  <h2>Role colors</h2>
  ${table([
    { label: "Role", render: (i) => esc(ROLE_LABEL(inst.roles[i])) },
    { label: "Original", render: (i) => `<span class="swatch-cell">${sw(o.assignment[i])}<span class="mono">${esc(o.assignment[i])}</span></span>` },
    { label: esc(SEL_LABEL[sel]), render: (i) => `<span class="swatch-cell">${sw(s.assignment[i])}<span class="mono">${esc(s.assignment[i])}</span> <span class="muted mono">${esc(s.candidate_ids[i])}</span></span>` },
    { label: "Changed", render: (i) => (o.assignment[i] !== s.assignment[i] ? '<span class="changed">changed</span>' : '<span class="muted">kept</span>') },
  ], inst.roles.map((_, i) => i))}

  <details open><summary>All representative palettes, ${esc(THEMES[theme])} K = ${esc(k)}</summary>
  ${table([
    { label: "Palette", render: (n) => (n === "original" ? esc(SEL_LABEL[n]) : `<a href="#/compare?${new URLSearchParams({ ...state, palette: n })}">${esc(SEL_LABEL[n])}</a>`) },
    { label: "Colors", render: (n) => `<span class="palette-strip">${inst.selections[n].assignment.map((h, i) => sw(h, `${inst.roles[i]} ${h}`)).join("")}</span>` },
    { label: "Separation (ΔE00)", num: true, render: (n) => fmt(inst.selections[n].separation_dE00, 2) },
    { label: "Fidelity (ΔE00)", num: true, render: (n) => fmt(inst.selections[n].fidelity_dE00, 2) },
    { label: "Full-render power (µW/px)", num: true, render: (n) => fmt(inst.selections[n].power_full_uW, 4) },
    { label: "Change", num: true, render: (n) => pct(inst.selections[n].power_change_pct, 1) },
    { label: "Contrast fails", num: true, render: (n) => int(inst.selections[n].wcag_failures) },
  ], ["original", ...OPT])}</details>

  <details><summary>Annotated contrast contexts (${esc(SEL_LABEL[sel])})</summary>
  ${table([
    { key: "context", label: "Context" },
    { label: "Ratio", num: true, render: (c) => fmt(c.ratio, 2) },
    { label: "Required", num: true, render: (c) => fmt(c.minimum, 1) },
    { label: "Result", render: (c) => (c.passes ? '<span class="tag good">passes</span>' : '<span class="tag bad">fails</span>') },
  ], s.contrast)}
  <p class="muted small">Ratios are computed for the annotated contexts only; this is not a WCAG conformance audit.</p></details>
  <p class="muted small">Sources: <code>${esc(s.source_render)}</code>, <code>experiments/phase3a/results.json</code>, <code>paper/evidence/tables/representative_palettes.csv</code>.</p>`;

  host.querySelectorAll("figure.render img").forEach((img) => img.addEventListener("error", () => {
    img.closest("figure").innerHTML = notice(`The stored render <code>${esc(img.getAttribute("src"))}</code> could not be loaded.`, "error");
  }));
  host.querySelectorAll("[data-seg] button").forEach((b) =>
    b.addEventListener("click", () => set({ [b.closest("[data-seg]").dataset.seg]: b.dataset.value })));
}
