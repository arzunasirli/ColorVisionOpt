import { getJSON, esc, fmt, int, precomputed, notice, errorBox, seg, table, sw, statusTag, instanceLabel, SEL_LABEL, ROLE_LABEL } from "../util.js";
import { scatter, legendHTML } from "../plot.js";
import { go, replaceParams } from "../app.js";

const INSTANCES = ["flatly-8", "flatly-16", "darkly-8", "darkly-16", "lux-8", "lux-16"];
const AXES = {
  s: { label: "Worst-case separation (raw ΔE00)", better: "higher is better" },
  f: { label: "Fidelity deviation (weighted ΔE00)", better: "lower is better" },
  p: { label: "Modeled power, encoded area approximation (µW/pixel)", better: "lower is better" },
};
const STYLE = {
  exact: { color: "var(--s1)", shape: "circle", size: 3.4, opacity: 0.55, order: 0 },
  partial: { color: "var(--s1)", shape: "circle", size: 3.4, opacity: 0.55, order: 0 },
  cover: { color: "var(--s3)", shape: "triangle", size: 4.6, opacity: 0.95, order: 1 },
  sampled: { color: "var(--s2)", shape: "diamond", size: 4.8, opacity: 0.95, order: 2 },
  reps: { color: "var(--s5)", shape: "square", size: 4.4, opacity: 1, order: 3 },
};
const TOLS = ["fine", "medium", "coarse"];
const key = (v) => v.join(",");

export default async function pareto(host, params) {
  const id = params.get("instance") ?? "darkly-8";
  if (!INSTANCES.includes(id)) {
    host.innerHTML = `<header class="page"><h1>Pareto Explorer</h1></header>${errorBox(`Unknown instance "${id}".`)}<p><a href="#/pareto">Open the default instance</a></p>`;
    return;
  }
  const [d, pal] = await Promise.all([getJSON(`data/pareto/${id}.json`), getJSON("data/palettes.json")]);
  const xa = AXES[params.get("x")] ? params.get("x") : "f";
  const ya = AXES[params.get("y")] ? params.get("y") : "s";
  const covers = Object.fromEntries(d.sets.filter((s) => s.kind === "cover").map((s) => [s.tolerance, s]));
  const tolReq = params.get("tol");
  const tol = covers[tolReq] ? tolReq : ["coarse", "medium", "fine"].find((t) => covers[t]);
  const exactSet = d.sets.find((s) => s.id === "exact");
  const sampled = d.sets.find((s) => s.id === "sampled");
  const show = new Set((params.get("show") ?? "exact,cover,sampled,reps").split(",").filter(Boolean));
  const state = { instance: id, x: xa, y: ya, tol, show: [...show].join(",") };

  // A stored render belongs to a point only if BOTH the objective vector and the candidate assignment match.
  const sels = pal.instances[id].selections;
  const assign = (n) => sels[n].candidate_ids.map((c) => +c.slice(1));
  const repsOf = (p) => Object.keys(sels).filter((n) => key(sels[n].encoded) === key(p.v) && assign(n).every((x, i) => x === p.c[i]));
  const allByKey = new Map();           // objective vector -> membership in each set (set membership is by vector)
  for (const s of d.sets) for (const p of s.points) {
    const e = allByKey.get(key(p.v)) ?? { p, sets: [] };
    e.sets.push(s);
    allByKey.set(key(p.v), e);
  }
  const seen = new Set(), repPoints = [];
  for (const s of d.sets) for (const p of s.points) {
    const k = `${key(p.v)}|${p.c.join(",")}`;
    if (!seen.has(k) && repsOf(p).length) { seen.add(k); repPoints.push(p); }
  }

  const mk = (s, style, label) => ({ id: s?.id ?? "reps", label, ...style, points: (s?.points ?? s).map((p) => ({ x: p[xa], y: p[ya], raw: p })) });
  const series = [];
  if (exactSet && show.has("exact")) series.push(mk(exactSet, STYLE[exactSet.kind], exactSet.label));
  if (tol && show.has("cover")) series.push(mk(covers[tol], STYLE.cover, covers[tol].label));
  if (show.has("sampled")) series.push(mk(sampled, STYLE.sampled, sampled.label));
  if (show.has("reps")) series.push({ ...mk(repPoints, STYLE.reps, "Rendered representative palettes"), id: "reps" });

  const checks = [
    exactSet && { v: "exact", label: exactSet.label, n: exactSet.points.length, st: STYLE[exactSet.kind] },
    tol && { v: "cover", label: `Additive ε-cover (${tol})`, n: covers[tol].points.length, st: STYLE.cover },
    { v: "sampled", label: sampled.label, n: sampled.points.length, st: STYLE.sampled },
    { v: "reps", label: "Rendered representative palettes", n: repPoints.length, st: STYLE.reps },
  ].filter(Boolean);
  const tolInfo = tol ? d.tolerances[tol] : null;

  host.innerHTML = `
  <header class="page">
    <h1>Pareto Explorer ${precomputed("Precomputed objective vectors")}</h1>
    <p class="lede">Objective vectors stored in the accepted checkpoints, re-evaluated from the instance tables during data preparation.
      Each set type carries a different guarantee: complete, partial, sampled or ε-covering.</p>
  </header>
  <div class="controls">
    <label class="control"><span>Instance</span><select data-k="instance">${INSTANCES.map((i) => `<option value="${i}"${i === id ? " selected" : ""}>${esc(instanceLabel(i))}</option>`).join("")}</select></label>
    <label class="control"><span>Horizontal axis</span><select data-k="x">${Object.entries(AXES).map(([k, a]) => `<option value="${k}"${k === xa ? " selected" : ""}>${esc(a.label)}</option>`).join("")}</select></label>
    <label class="control"><span>Vertical axis</span><select data-k="y">${Object.entries(AXES).map(([k, a]) => `<option value="${k}"${k === ya ? " selected" : ""}>${esc(a.label)}</option>`).join("")}</select></label>
    <div class="control"><span>Additive cover tolerance</span>${seg("tol", TOLS.map((t) => ({ value: t, label: t[0].toUpperCase() + t.slice(1), disabled: !covers[t], title: covers[t] ? covers[t].label : "Not attempted for this instance" })), tol ?? "", "ε-cover tolerance")}</div>
  </div>
  <div class="checks" role="group" aria-label="Visible sets">${checks.map((c) => `<label><input type="checkbox" data-show="${c.v}"${show.has(c.v) ? " checked" : ""}>
    <svg width="12" height="12" viewBox="0 0 14 14" aria-hidden="true"><path d="${c.st.shape === "circle" ? "M2.5,7a4.5,4.5 0 1,0 9,0a4.5,4.5 0 1,0 -9,0" : c.st.shape === "diamond" ? "M7,1L13,7L7,13L1,7Z" : c.st.shape === "triangle" ? "M7,1.5L13,12L1,12Z" : "M2,2h10v10h-10Z"}" fill="${c.st.color}"/></svg>
    ${esc(c.label)} <span class="muted">(${int(c.n)})</span></label>`).join("")}</div>
  ${xa === ya ? notice("Both axes show the same objective; choose different objectives to see a trade-off.") : ""}
  <div class="split">
    <div>
      <div class="plot-toolbar"><span>Scroll or use the buttons to zoom, drag to pan, click a point to inspect. With the plot focused: arrow keys move between points, Enter inspects, + / − zoom, 0 resets.</span>
        <span><button type="button" class="plain" data-zoom="0.7">Zoom in</button> <button type="button" class="plain" data-zoom="1.4">Zoom out</button> <button type="button" class="plain" data-zoom="reset">Reset view</button></span></div>
      <div class="plot" id="pareto-plot"></div>
      ${legendHTML(series.map((s) => ({ label: s.label, color: s.color, shape: s.shape })))}
      ${series.length ? "" : notice("No set is selected.")}
    </div>
    <aside class="inspector" id="inspector" aria-live="polite"><h3>Selected point</h3><p class="muted">Click a point in the plot to see its objectives and palette assignment.</p></aside>
  </div>

  <h2>Sets for ${esc(instanceLabel(id))}</h2>
  ${table([
    { label: "Set", render: (s) => esc(s.label) },
    { label: "Points", num: true, render: (s) => int(s.points.length) },
    { label: "Status", render: (s) => statusTag(s.status) },
    { label: "Primary certification", render: (s) => esc(s.primary) },
    { label: "Independent coverage / completeness check", render: (s) => statusTag(s.cpsat_coverage) },
    { label: "Member nondominance check", render: (s) => esc(s.cpsat_members) },
    { label: "Checkpoint", render: (s) => `<code>${esc(s.source)}</code>` },
  ], d.sets)}
  ${d.not_attempted.length ? notice(`Not attempted in the stored accepted-phase data for this instance: ${d.not_attempted.map(esc).join("; ")}.`) : ""}
  ${notice("Stored accepted-phase results (Phases 1–5). Later research phases extended them: flatly-8 (1,680 vectors), lux-8 (1,050) and darkly-16 (3,990) are complete encoded Pareto fronts, flatly-16 (5,303) and lux-16 (3,173) are certified partial fronts, and all 18 ε-covers are complete and coverage-certified. Those larger sets are not loaded here; the final table is the repository file paper/evidence/tables/final_results.csv (not served by the Studio).")}
  ${tolInfo ? `<p class="small">Tolerance <strong>${esc(tol)}</strong>: a representative ε-covers a vector when it is within ${fmt(tolInfo.separation_dE00, 1)} ΔE00 separation,
    ${fmt(tolInfo.fidelity_dE00, 2)} weighted ΔE00 fidelity and ${fmt(tolInfo.power_uW, 4)} µW/pixel modeled power of it. These are computational tolerances, not perceptual thresholds.</p>` : ""}
  <p class="muted small">Power on this page is derived from the integer objective (F3 · p<sub>ref</sub> / Q), the encoded area approximation used by the solvers.
    Unrounded area-approximation and full-render power exist only for the rendered representative palettes.</p>
  <details id="data-table"><summary>Table of the visible points</summary><div class="scroll" id="table-host"></div></details>`;

  // controls
  host.querySelectorAll("select[data-k]").forEach((el) => el.addEventListener("change", () => go("pareto", { ...state, [el.dataset.k]: el.value })));
  host.querySelectorAll('[data-seg="tol"] button').forEach((b) => b.addEventListener("click", () => go("pareto", { ...state, tol: b.dataset.value })));
  host.querySelectorAll("input[data-show]").forEach((el) => el.addEventListener("change", () => {
    const next = new Set(show);
    el.checked ? next.add(el.dataset.show) : next.delete(el.dataset.show);
    go("pareto", { ...state, show: [...next].join(",") });
  }));

  const inspector = host.querySelector("#inspector");
  const describe = (p) => {
    const e = allByKey.get(key(p.v));
    const reps = repsOf(p);
    const pals = pal.instances[id];
    const rendered = reps.map((r) => ({ r, s: pals.selections[r] }));
    inspector.innerHTML = `<h3>Selected point</h3>
      <dl class="kv">
        <dt>Separation</dt><dd>${fmt(p.s, 2)} ΔE00</dd>
        <dt>Fidelity deviation</dt><dd>${fmt(p.f, 2)} ΔE00</dd>
        <dt>Modeled power (encoded)</dt><dd>${fmt(p.p, 4)} µW/px</dd>
        <dt>Encoded vector</dt><dd class="mono">(${p.v.map(int).join(", ")})</dd>
      </dl>
      <p class="small"><strong>Member of:</strong> ${e.sets.map((s) => esc(s.label)).join("; ")}</p>
      ${rendered.length ? rendered.map(({ r, s }) => `<p class="small"><strong>${esc(SEL_LABEL[r])}</strong> representative: full-render power ${fmt(s.power_full_uW, 4)} µW/px (${s.power_change_pct > 0 ? "+" : ""}${fmt(s.power_change_pct, 1)}%).
        <a href="#/compare?${new URLSearchParams({ theme: d.theme, k: d.k, palette: r === "original" ? "balanced" : r, vision: "normal" })}">View stored renders</a></p>`).join("")
        : '<p class="muted small">No render or full-render power is stored for this point (a render is attached only when both the objective vector and the candidate assignment match a rendered palette).</p>'}
      <table><thead><tr><th>Role</th><th>Candidate</th><th>Color</th></tr></thead><tbody>
      ${d.roles.map((r, i) => {
        const cid = `c${String(p.c[i]).padStart(2, "0")}`;
        const hex = d.candidates[r][cid];
        return `<tr><td>${esc(ROLE_LABEL(r))}</td><td class="mono">${esc(cid)}${cid === "c00" ? ' <span class="muted">(original)</span>' : ""}</td><td><span class="swatch-cell">${sw(hex)}<span class="mono">${esc(hex)}</span></span></td></tr>`;
      }).join("")}</tbody></table>`;
  };

  const plotHost = host.querySelector("#pareto-plot");
  const ptParam = params.get("pt");
  const initial = ptParam && allByKey.get(ptParam)?.p;
  const plot = scatter(plotHost, series, {
    xLabel: AXES[xa].label, yLabel: AXES[ya].label,
    tip: (pt, s) => `<strong>${esc(s.label)}</strong><br>Separation ${fmt(pt.raw.s, 2)} ΔE00<br>Fidelity ${fmt(pt.raw.f, 2)} ΔE00<br>Power ${fmt(pt.raw.p, 4)} µW/px`,
    onSelect: (pt) => {
      describe(pt.raw);
      replaceParams("pareto", { ...state, pt: key(pt.raw.v) });
    },
    selected: initial ? { x: initial[xa], y: initial[ya] } : null,
  });
  plotHost.studioPlot = plot;
  plotHost.dataset.points = String(series.reduce((n, s) => n + s.points.length, 0));
  if (initial) describe(initial);
  host.querySelectorAll("[data-zoom]").forEach((b) => b.addEventListener("click", () => (b.dataset.zoom === "reset" ? plot.reset() : plot.zoom(+b.dataset.zoom))));

  host.querySelector("#data-table").addEventListener("toggle", (ev) => {
    if (!ev.target.open || ev.target.dataset.done) return;
    ev.target.dataset.done = "1";
    const rows = series.filter((s) => s.id !== "reps").flatMap((s) => s.points.map((p) => ({ set: s.label, ...p.raw })));
    rows.sort((a, b) => b.s - a.s || a.f - b.f);
    host.querySelector("#table-host").innerHTML = table([
      { label: "Set", render: (r) => esc(r.set) },
      { label: "Separation (ΔE00)", num: true, render: (r) => fmt(r.s, 2) },
      { label: "Fidelity (ΔE00)", num: true, render: (r) => fmt(r.f, 2) },
      { label: "Power, encoded (µW/px)", num: true, render: (r) => fmt(r.p, 4) },
      { label: "Encoded vector", render: (r) => `<span class="mono">(${r.v.join(", ")})</span>` },
    ], rows);
  });
}
