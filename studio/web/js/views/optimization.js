// Optimization workspace: a single step-by-step flow over one job chain. Everything shown here comes from the live engine.
import { esc, fmt, int, pct, notice, errorBox, seg, table, sw, tag } from "../util.js";
import { api, sourcePicker, poll, statusPanel, bindCancel, visionFigure, outcomeTag, graphSVG, OUTCOME } from "../live.js";
import { reviewHTML, approvalsHTML, exportHTML, bindReview } from "./review.js";
import { go } from "../app.js";

const STEPS = [["select", "Select interface"], ["optimize", "Optimize"], ["results", "Results"]];
// Older step addresses (eight-step workflow) still resolve to the step that now holds their content.
const LEGACY = { source: "select", analyze: "select", configure: "optimize", compare: "results", review: "results", verify: "results", export: "results" };
const VIS = ["normal", "protanopia", "deuteranopia", "tritanopia"];
const VLABEL = { normal: "Normal vision", protanopia: "Protan", deuteranopia: "Deutan", tritanopia: "Tritan" };
const OBJ = { minimum_deviation: "Minimum design deviation", separation_first: "Maximum separation (separation first)" };
const POL = { F5: "Standard semantic floors (F5)", P: "Strict preservation (P)" };
const uw = (mw) => (mw == null ? null : mw * 1000);
const href = (job, step, vision) => `#/optimization?${new URLSearchParams({ ...(job ? { job } : {}), step, ...(vision && vision !== "normal" ? { vision } : {}) })}`;

function availability(job) {
  return { select: true, optimize: !!job.analysis?.graph, results: job.params.mode === "optimize" };
}
const WHY = { optimize: "Select and analyse an interface first", results: "Run an optimization first" };

function stepperHTML(job, current, av, vision) {
  const idx = STEPS.findIndex(([id]) => id === current);
  return `<ol>${STEPS.map(([id, label], i) => {
    const on = av ? av[id] : id === "select";
    const inner = `<span class="n">${i + 1}</span>${esc(label)}`;
    const done = on && i < idx && (id !== "select" || !!job?.analysis?.graph);
    const cls = id === current ? "current" : done ? "done" : "";
    return `<li class="${cls}">${on ? `<a href="${href(job?.id, id, vision)}"${id === current ? ' aria-current="step"' : ""}>${inner}</a>` : `<span class="off" aria-disabled="true" title="${esc(WHY[id] ?? "")}">${inner}</span>`}</li>`;
  }).join("")}</ol>`;
}
const nextLink = (job, step, label, av) => (av[step] ? `<p class="next"><a class="primary-link" href="${href(job.id, step)}">${esc(label)} →</a></p>` : "");
const jump = (target, label) => `<p class="next"><button type="button" class="primary" data-scroll="${target}">${esc(label)} ↓</button></p>`;

const FAILED = ["INFEASIBLE", "ABSTAINED", "RESOURCE_LIMIT", "INCOMPLETE_LOAD", "TIMEOUT", "INTERNAL_ERROR"];
function resultState(s) {
  const rd = s.readiness, bind = s.approval_binding ?? {}, ver = rd.independent_verification ?? {};
  if (s.application.ready) return "ok";
  if (FAILED.includes(s.engine_status) || (bind.stale ?? []).length || (bind.invalid ?? []).length || (ver.run && !ver.passed) || (s.studio_binding && !s.studio_binding.config_match)) return "blocked";
  return "pending";
}
function bannerHTML(s) {
  const st = s.engine_status, state = resultState(s);
  if (state === "ok") return `<div class="banner good"><strong>Ready to apply.</strong> The optimization succeeded, every decision and approval is in place and the independent verification passed.</div>`;
  if (st === "CONVERGED_NO_DETECTED_VIOLATIONS") return `<div class="banner good"><strong>Optimization succeeded.</strong> The solve is certified and no contrast or semantic violation was detected.${state === "pending" ? ' <span class="pend">Decisions are still needed before it can be applied (below).</span>' : ""}</div>`;
  if (st === "REVIEW_REQUIRED") return `<div class="banner warn"><strong>Semantic regression found.</strong> The optimized palette made at least one detected state pair less distinguishable. Review the items and re-optimize.</div>`;
  if (st === "INFEASIBLE") return `<div class="banner bad"><strong>Failed: infeasible.</strong> The constraints cannot all be met. Nothing was relaxed.</div>`;
  if (st === "ABSTAINED") return `<div class="banner bad"><strong>Not optimized.</strong> The engine declined to run${s.abstain_reason ? `: ${esc(s.abstain_reason)}` : ""}.</div>`;
  return state === "blocked" ? `<div class="banner bad"><strong>Blocked.</strong> See the reasons below.</div>` : `<div class="banner warn"><strong>Decisions pending.</strong></div>`;
}
function guideHTML(job, s) {
  const rd = s.readiness, pr = (rd.pending_review_items ?? []).length, pd = (rd.pending_design_approvals ?? []).length, un = rd.unsupported_contexts && !rd.unsupported_acknowledged;
  if (s.application.ready) return jump("export-sec", "Export the verified CSS");
  if (["INFEASIBLE", "ABSTAINED"].includes(s.engine_status)) return `<p class="next"><a class="primary-link" href="${href(job.id, "optimize")}">Change the optimization settings →</a></p>`;
  if (pr) return jump("review-sec", `Resolve ${pr} required review item${pr === 1 ? "" : "s"}`);
  if (pd || un) return jump("verify-sec", "Approve changes and verify");
  return "";
}

export default async function optimization(host, params, { isCurrent }) {
  const jobId = params.get("job");
  const vision = VIS.includes(params.get("vision")) ? params.get("vision") : "normal";
  host.innerHTML = `
  <header class="page"><h1>Optimization <span class="precomputed live-badge">Live engine</span></h1>
    <p class="lede">Keep the colours of an interface distinguishable for people with colour-vision deficiency while changing the design as little as possible.</p></header>
  <nav class="stepper" id="stepper" aria-label="Workflow steps"></nav><div id="panel"></div>`;
  const stepper = host.querySelector("#stepper"), panel = host.querySelector("#panel");
  if (!jobId) {
    stepper.innerHTML = stepperHTML(null, "select", null, vision);
    await selectPanel(panel, null, vision, { select: true });
    return;
  }
  let last = null;
  await new Promise((resolve) => {
    poll(jobId, (job, err) => {
      if (err) { panel.innerHTML = errorBox(err.message); return resolve(); }
      const av = availability(job);
      let step = LEGACY[params.get("step")] ?? params.get("step");
      if (!STEPS.some(([id]) => id === step) || !av[step]) step = job.params.mode === "analyze" ? "select" : "results";
      stepper.innerHTML = stepperHTML(job, step, av, vision);
      const key = `${step}|${job.status.final}|${!!job.analysis}`;
      if (step !== "optimize" || key !== last) {   // the settings form is rendered once; status views follow the job
        if (step === "optimize" && key === last) return;
        last = key;
        renderPanel(panel, job, step, vision, av);
      }
      if (job.status.final) resolve();
    }, isCurrent);
  });
}

function renderPanel(panel, job, step, vision, av) {
  if (step === "select") return selectPanel(panel, job, vision, av);
  bindable(panel, step === "optimize" ? configureHTML(job) : resultsHTML(job, job.summary, vision, av));
  bindCancel(panel, job.id);
  if (step === "optimize") bindConfigure(panel, job);
  if (step === "results") {
    panel.querySelectorAll('[data-seg="vision"] button').forEach((b) => b.addEventListener("click", () => go("optimization", { job: job.id, step: "results", vision: b.dataset.value })));
    panel.querySelectorAll("[data-scroll]").forEach((b) => b.addEventListener("click", () => panel.querySelector(`#${b.dataset.scroll}`)?.scrollIntoView({ block: "start" })));
    if (job.summary) bindReview(panel, job, job.summary);
  }
}
const bindable = (panel, html) => { panel.innerHTML = html; };

// ------------------------------------------------------------------ 1 Select interface (with analysis)
async function selectPanel(panel, job, vision, av) {
  panel.innerHTML = `
  ${job ? analysisHTML(job, vision, av) : `<h2>Select an interface</h2><p class="lede">Start with a bundled example or upload your own HTML and CSS. The page is analysed in an isolated browser; nothing is changed.</p>`}
  ${job ? '<details class="technical"><summary>Select a different interface</summary>' : ""}
  <div id="picker"></div>
  <div class="actions"><button type="button" class="primary" id="go">Analyze interface</button></div><div id="submit-msg"></div>
  ${job ? "</details>" : ""}
  <details class="technical"><summary>Job history</summary><div id="recent"></div></details>`;
  bindCancel(panel, job?.id);
  if (job?.analysis?.graph) bindAnalysis(panel, job);
  const read = await sourcePicker(panel.querySelector("#picker"));
  panel.querySelector("#go")?.addEventListener("click", async () => {
    const msg = panel.querySelector("#submit-msg");
    try {
      const { id } = await api("api/jobs", { mode: "analyze", source: await read() });
      go("optimization", { job: id, step: "select" });
    } catch (e) {
      if (msg?.isConnected) msg.innerHTML = errorBox(`${e.outcome ? `${e.outcome}: ` : ""}${e.message}`);
    }
  });
  api("api/jobs").then((jobs) => {
    const rec = panel.querySelector("#recent");
    if (!rec?.isConnected) return;
    rec.innerHTML = jobs.length ? table([
      { label: "Started", render: (j) => `<a href="${href(j.id, j.mode === "analyze" ? "select" : "results")}">${esc(new Date(j.created * 1000).toLocaleTimeString("en-GB"))}</a>` },
      { label: "Mode", render: (j) => esc(j.mode) }, { label: "Source", render: (j) => esc(j.label) },
      { label: "Outcome", render: (j) => (j.status.final ? outcomeTag(j.status.outcome) : `${esc(j.status.state)} — ${esc(j.status.phase)}`) },
    ], jobs.slice(0, 10)) : notice("No jobs yet.");
  }).catch(() => {});
}

// ------------------------------------------------------------------ 2 Analyze
function analysisHTML(job, vision, av) {
  let html = `<h2>Analysis</h2>${statusPanel(job)}`;
  const a = job.analysis;   // the engine writes the analysis before the job ends, so show it as soon as it exists
  if (!a) return html + (job.status.final ? notice("No analysis was produced for this job.", "error") : notice("The analysis is still running."));
  const ld = a.load;
  if (ld.blocked_hosts.length) html += notice(`<strong>Blocked requests:</strong> ${ld.blocked_hosts.map((h) => `<code>${esc(h)}</code>`).join(", ")}.
    ${ld.font_only_blocked ? "Only external web fonts were blocked; the page was analysed with local fallback fonts, as in the accepted loaders." : "<code>cvo-local.test</code> means a file referenced by the page is missing from the input."}`, ld.font_only_blocked ? "" : "error");
  if (ld.script_errors?.length) html += notice(`<strong>Script errors:</strong> ${ld.script_errors.map(esc).join("; ")}`, "error");
  if (a.preflight) {
    const p = a.preflight;
    html += `<p class="small">Preflight: ${int(p.elements)} DOM elements (limit ${int(p.limits.elements)}), scroll height ${int(p.scroll_height)} px (limit ${int(p.limits.scroll_height)}).
      ${p.exceeded.length ? `<strong>Exceeded: ${esc(p.exceeded.join(", "))}</strong>` : "Within the analyzer's resource limits."}</p>`;
  }
  if (!a.graph) return html;
  const g = a.graph, sem = a.semantic, fixed = g.nodes.filter((n) => !n.editable), flagged = g.nodes.filter((n) => n.flags?.length);
  const ctxFlag = g.contexts.filter((c) => c.flags?.length), p5 = sem.review_groups.filter((x) => x.category === "P5_UNMEASURABLE");
  const byHex = (id) => g.nodes.find((n) => n.id === id)?.hex ?? "#ffffff";
  html += `
  <div class="stats">
    <div class="stat"><b>${g.nodes.length}</b><span>colour roles (${g.nodes.length - fixed.length} editable, ${fixed.length} fixed)</span></div>
    <div class="stat"><b>${g.edges.length}</b><span>separation relations (${g.edges.filter((e) => e.critical).length} critical)</span></div>
    <div class="stat"><b>${g.contexts.length}</b><span>contrast contexts</span></div>
    <div class="stat"><b>${sem.high_confidence.length} / ${sem.review_items}</b><span>high-confidence semantic relations / review items</span></div>
    <div class="stat"><b>${g.warnings.length + flagged.length + ctxFlag.length + p5.length}</b><span>unsupported or flagged elements</span></div>
  </div>
  <div class="select-preview">
    <div><div class="controls"><div class="control"><span>Vision</span>${seg("vision", VIS.map((v) => ({ value: v, label: VLABEL[v] })), vision)}</div></div>
      ${visionFigure(job.id, "original", "Original page", vision, job.files)}
      <p class="muted small">Full-page render by the engine browser; simulated views use the project's Machado protan/deutan and Brettel tritan implementation.</p></div>
  </div>
  <details class="technical"><summary>Semantic colour graph</summary>
    <div><div class="plot graph" id="graph"></div>
      <p class="muted small">Each circle is a detected role in its original colour; lines are separation relations (blue: critical) and dashed lines contrast contexts; a dashed red outline marks a fixed or flagged role. Hover for details.</p></div>
  </details>
  <p class="small">${g.warnings.length} unsupported elements were found; they keep their original colours and are listed below, never silently ignored.</p>
  <details class="technical"><summary>Unsupported and flagged content</summary>
  ${g.warnings.length ? table([{ label: "Reason", render: (w) => esc(w.reason) }, { label: "Element path", render: (w) => `<code>${esc(w.path)}</code>` }], g.warnings, "scroll") : notice("The extractor reported no unsupported elements.")}
  <p class="small">${flagged.length} roles carry extraction flags, ${fixed.length} roles are fixed, ${ctxFlag.length} contrast contexts carry flags and ${p5.length} review groups are unmeasurable. They keep their original colours and are never silently ignored.</p>
  </details>
  <details class="technical"><summary>Colour roles (${g.nodes.length})</summary>${table([
    { label: "Role", render: (n) => `<span class="mono">${esc(n.id)}</span>` }, { label: "Kind", render: (n) => esc(n.kind + (n.subtype ? ` (${n.subtype})` : "")) },
    { label: "Property", render: (n) => `<span class="mono">${esc(n.property)}</span>` },
    { label: "Original colour", render: (n) => `<span class="swatch-cell">${sw(n.hex)}<span class="mono">${esc(n.hex)}</span>${n.opacity != null && n.opacity < 1 ? ` α ${fmt(n.opacity, 2)}` : ""}</span>` },
    { label: "Occurrences", num: true, render: (n) => int(n.occurrences) }, { label: "Editable", render: (n) => (n.editable ? "yes" : '<span class="tag warn">fixed</span>') },
    { label: "Flags", render: (n) => esc((n.flags || []).join(", ") || "—") }], g.nodes, "scroll")}</details>
  <details class="technical"><summary>Relations (${g.edges.length} separation, ${sem.high_confidence.length} semantic)</summary>${table([
    { label: "Roles", render: (e) => `<span class="mono">${esc(e.left)} – ${esc(e.right)}</span>` }, { label: "Kind", render: (e) => esc(e.kind) },
    { label: "Critical", render: (e) => (e.critical ? "yes" : "no") }, { label: "Confidence", render: (e) => esc(e.confidence) }], g.edges, "scroll")}
    ${sem.high_confidence.length ? table([{ label: "Property", render: (r) => `<span class="mono">${esc(r.property)}</span>` }, { label: "States", render: (r) => esc((r.states || []).join(" vs ")) },
      { label: "Original robust ΔE00", num: true, render: (r) => fmt(r.original_robust_de00, 2) }, { label: "Reason", render: (r) => esc(r.reason) }], sem.high_confidence, "scroll") : ""}</details>
  <details class="technical"><summary>Contrast contexts (${g.contexts.length})</summary>${table([
    { label: "Context", render: (c) => `<span class="mono">${esc(c.id)}</span>` },
    { label: "Foreground", render: (c) => `<span class="swatch-cell">${sw(byHex(c.foreground))}<span class="mono">${esc(c.foreground)}</span></span>` },
    { label: "Background", render: (c) => `<span class="swatch-cell">${sw(byHex(c.background))}<span class="mono">${esc(c.background)}</span></span>` },
    { label: "Required ratio", num: true, render: (c) => fmt(c.minimum_ratio, 1) }, { label: "Confidence", render: (c) => esc(c.confidence) },
    { label: "Flags", render: (c) => esc((c.flags || []).join(", ") || "—") }], g.contexts, "scroll")}
    <p class="muted small">Measured ratios come from the optimization run's render audit.</p></details>
  <p class="muted small">Source fingerprint <span class="mono">${esc(a.source_sha256?.slice(0, 16))}</span>. ${sem.review_items} review items are decided in the Review step.</p>
  ${nextLink(job, "optimize", "Continue to optimize", av)}`;
  return html;
}
function bindAnalysis(panel, job) {
  const g = job.analysis?.graph;
  if (g) {
    const host = panel.querySelector("#graph");
    if (!host) throw new Error("The analysis has an extracted graph but the page has no graph container; this is a rendering fault.");
    graphSVG(host, g);
  }
  panel.querySelectorAll('[data-seg="vision"] button').forEach((b) => b.addEventListener("click", () => go("optimization", { job: job.id, step: "analyze", vision: b.dataset.value })));
}

// ------------------------------------------------------------------ 3 Configure
function configureHTML(job) {
  const o = job.params.mode === "optimize" ? job.params.options : { objective: "minimum_deviation", policy: "F5", role_budget: 64, group_roles: false };
  return `
  <h2>Optimize</h2>
  <p class="small">Source: <strong>${esc(job.params.label)}</strong>${job.params.mode === "optimize" ? " — settings of the current optimization are shown; running again starts a new, separate optimization of the same source." : ""}</p>
  <fieldset class="source"><legend>Optimization preferences</legend>
    <div class="control"><span>What to optimize first</span>${seg("objective", Object.entries(OBJ).map(([v, l]) => ({ value: v, label: l })), o.objective)}</div>
    <dl class="defs small">
      <dt>Minimum design deviation (default)</dt><dd>Change colours as little as possible while still meeting every contrast and distinguishability rule. Separation is improved second.</dd>
      <dt>Maximum separation</dt><dd>Make the hardest-to-tell-apart pair as distinguishable as possible first, even if more colours change. Deviation is minimized second.</dd>
    </dl>
    <div class="control"><span>How strictly to protect state colours</span>${seg("policy", Object.entries(POL).map(([v, l]) => ({ value: v, label: l })), o.policy)}</div>
    <dl class="defs small">
      <dt>Standard, F5 (default)</dt><dd>Detected state pairs (for example success and danger) must stay at least 5 ΔE00 apart under simulated colour-vision deficiency.</dd>
      <dt>Strict preservation, P</dt><dd>Each such pair must also stay at least as distinct as it was originally. If that cannot be met the result is infeasible; the engine never falls back to Standard.</dd>
    </dl>
    <p class="muted small">Modeled power is always minimized last, and only as a model estimate.</p>
    <details class="technical"><summary>Advanced settings</summary>
    <div class="controls">
      <label class="control"><span>Editable role budget</span><input type="number" id="budget" min="8" max="256" step="1" value="${o.role_budget}"></label>
      <label class="control checkbox"><input type="checkbox" id="grouping"${o.group_roles ? " checked" : ""}> Safe role grouping</label>
    </div>
    <p class="muted small">The role budget caps how many colour roles may change. If more roles are editable than the budget allows, the engine abstains rather than dropping roles; safe grouping merges identical, non-semantic paints. Minimum-power and balanced selections exist only in the precomputed <a href="#/pareto">Pareto Explorer</a>.</p></details>
    ${colourGroupsHTML(job)}
    <button type="button" class="primary" id="go">Run optimization</button><div id="submit-msg"></div>
  </fieldset>`;
}
function pickableColours(job) {
  const m = new Map();
  for (const n of job.analysis?.graph?.nodes ?? []) {
    if (!n.editable || n.property !== "background-color" || !/^#[0-9a-f]{6}$/i.test(n.hex ?? "")) continue;
    const k = n.hex.toLowerCase(), e = m.get(k) ?? { hex: k, elements: 0 };
    e.elements += n.occurrences ?? 1;
    m.set(k, e);
  }
  return [...m.values()].sort((a, b) => b.elements - a.elements);
}
function colourGroupsHTML(job) {
  const cols = pickableColours(job);
  if (!cols.length) return "";
  return `<div class="colour-groups"><span class="control-label">Colours that must stay distinguishable <span class="muted">(optional)</span></span>
    <div id="suggestions"></div>
    <p class="muted small">Select colours that carry meaning on their own, such as route lines, chart series, map categories or project colours, and confirm them as a group.
      Every pair in a confirmed group becomes a hard rule: at least 5 ΔE00 apart under normal, protan, deutan and tritan simulation, including pairs that are hard to tell apart today.
      Elements that share a colour keep sharing it, and each confirmed colour stays at least as visible against its background as before (up to 3:1). If the rules cannot all be met the result is reported as infeasible; nothing is relaxed. Nothing is selected for you.</p>
    <div class="colour-picker">${cols.map((c) => `<label class="colour-opt"><input type="checkbox" data-colour="${esc(c.hex)}">${sw(c.hex)}<span class="mono">${esc(c.hex)}</span><small>${int(c.elements)} element${c.elements === 1 ? "" : "s"}</small></label>`).join("")}</div>
    <div class="actions"><input type="text" id="group-name" maxlength="60" placeholder="Group name, e.g. Route lines"><button type="button" class="plain" id="add-group">Confirm selected colours as a group</button></div>
    <div id="group-msg"></div><ul class="confirmed-groups" id="groups"></ul></div>`;
}

function bindConfigure(panel, job) {
  const key = `cvo-groups:${job.id}`;
  let stored = null;
  try { stored = JSON.parse(sessionStorage.getItem(key) ?? "null"); } catch { stored = null; }
  const groups = Array.isArray(stored) ? stored : job.params.mode === "optimize" ? structuredClone(job.params.options.categorical_groups ?? []) : [];
  const save = () => sessionStorage.setItem(key, JSON.stringify(groups));   // survives moving between steps
  const drawGroups = () => {
    const ul = panel.querySelector("#groups");
    if (!ul) return;
    ul.innerHTML = groups.map((g, i) => `<li><strong>${esc(g.name)}</strong> <span class="palette-strip">${g.colors.map((c) => sw(c)).join("")}</span>
      <span class="muted small">${g.colors.length} colours · ${g.colors.length * (g.colors.length - 1) / 2} pairs</span> <button type="button" class="plain" data-remove="${i}">Remove</button></li>`).join("");
    ul.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", () => { groups.splice(+b.dataset.remove, 1); save(); drawGroups(); }));
  };
  drawGroups();
  // Suggested task group for bundled examples (verified fixture metadata). It is only applied after one explicit click.
  if (job.params.source && job.params.source !== "upload") api("api/examples").then((ex) => {
    const box = panel.querySelector("#suggestions"), meta = ex.find((e) => e.id === job.params.source);
    if (!box?.isConnected || !meta?.task_groups?.length) return;
    box.innerHTML = meta.task_groups.map((g, i) => `<div class="suggestion"><strong>Suggested for this example: ${esc(g.name)}</strong>
      <span class="palette-strip">${g.colors.map((c) => sw(c)).join("")}</span><span class="muted small">${g.colors.length} colours</span>
      <button type="button" class="plain" data-suggest="${i}">Confirm this group</button></div>`).join("");
    box.querySelectorAll("[data-suggest]").forEach((b) => b.addEventListener("click", () => {
      const g = meta.task_groups[+b.dataset.suggest], used = new Set(groups.flatMap((x) => x.colors)), msg = panel.querySelector("#group-msg");
      if (groups.some((x) => x.name === g.name && x.colors.join() === g.colors.join())) { msg.innerHTML = notice("This group is already confirmed."); return; }
      if (g.colors.some((c) => used.has(c))) { msg.innerHTML = errorBox("Some of these colours already belong to a confirmed group; remove it first."); return; }
      groups.push({ name: g.name, property: g.property, colors: [...g.colors].sort() });
      save();
      drawGroups();
    }));
  }).catch(() => {});
  panel.querySelector("#add-group")?.addEventListener("click", () => {
    const picked = [...panel.querySelectorAll(".colour-opt input:checked")].map((x) => x.dataset.colour);
    const name = panel.querySelector("#group-name").value.trim(), msg = panel.querySelector("#group-msg");
    const used = new Set(groups.flatMap((g) => g.colors));
    if (picked.length < 2) { msg.innerHTML = errorBox("Select at least two colours."); return; }
    if (!name) { msg.innerHTML = errorBox("Give the group a name."); return; }
    if (picked.some((c) => used.has(c))) { msg.innerHTML = errorBox("A colour can belong to one group only."); return; }
    groups.push({ name, property: "background-color", colors: picked.sort() });
    save();
    msg.innerHTML = "";
    panel.querySelectorAll(".colour-opt input:checked").forEach((x) => (x.checked = false));
    panel.querySelector("#group-name").value = "";
    drawGroups();
  });
  const choice = { objective: panel.querySelector('[data-seg="objective"] [aria-pressed="true"]').dataset.value, policy: panel.querySelector('[data-seg="policy"] [aria-pressed="true"]').dataset.value };
  panel.querySelectorAll("fieldset [data-seg] button").forEach((b) => b.addEventListener("click", () => {
    const g = b.closest("[data-seg]");
    choice[g.dataset.seg] = b.dataset.value;
    g.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  }));
  panel.querySelector("#go").addEventListener("click", async () => {
    const msg = panel.querySelector("#submit-msg");
    if (msg) msg.innerHTML = "";
    try {
      const unconfirmed = panel.querySelectorAll(".colour-opt input:checked").length;
      if (unconfirmed) throw new Error(`${unconfirmed} selected colour${unconfirmed === 1 ? " is" : "s are"} not yet confirmed as a group. Name the group and press "Confirm selected colours as a group", or clear the selection.`);
      const options = { ...choice, role_budget: Number(panel.querySelector("#budget").value), group_roles: panel.querySelector("#grouping").checked, categorical_groups: groups };
      if (!Number.isInteger(options.role_budget)) throw new Error("The role budget must be a whole number.");
      const { id } = await api("api/jobs", { mode: "optimize", source_job: job.id, options });
      go("optimization", { job: id, step: "results" });
    } catch (e) {
      if (msg?.isConnected) msg.innerHTML = errorBox(`${e.outcome ? `${e.outcome}: ` : ""}${e.message}`);
    }
  });
}

// ------------------------------------------------------------------ 4 Optimize
function readinessHTML(s) {
  const rd = s.readiness, ver = rd.independent_verification || { run: false }, pendDesign = rd.pending_design_approvals || [], state = resultState(s);
  return `
  <div class="readiness ${state}${state === "pending" ? " waiting" : ""}" id="readiness">
    <div class="ready-head">${state === "ok" ? tag("Engine reports ready to apply", "good") : tag("Not ready to apply", state === "blocked" ? "bad" : "warn")}
      <span class="muted small">Readiness is decided by the engine and re-checked on the server before any CSS export.</span></div>
    ${s.abstain_reason ? `<p class="small"><strong>Engine abstained:</strong> ${esc(s.abstain_reason)}. No constraint was relaxed and no palette was produced.</p>` : ""}
    ${s.engine_status === "INFEASIBLE" ? `<p class="small"><strong>Infeasible:</strong> the requested constraints cannot all be satisfied; the engine did not relax any of them.</p>` : ""}
    <ul>${(s.application.blocking_reasons || []).map((r) => `<li>${esc(r.replace(/^solver\/loop status (\w+)$/, (_, c) => `Solver outcome: ${OUTCOME[c]?.[0] ?? c}`))}</li>`).join("")}</ul>
    <details class="tech"><summary>Engine's blocking reasons, verbatim</summary><ul class="small">${(s.application.blocking_reasons || []).map((r) => `<li>${esc(r)}</li>`).join("")}</ul></details>
    <p class="readiness-counts">${int((rd.pending_review_items || []).length)} review items · ${int(pendDesign.length)} design approvals · ${int(rd.unsupported_contexts)} unsupported contexts ${rd.unsupported_acknowledged ? "(acknowledged)" : "(not acknowledged)"}</p>
    <details class="technical"><summary>Verification details</summary><div class="indicators">
      <div><span class="muted small">Solver outcome</span><br>${outcomeTag(rd.solver_status)}${rd.certified ? " · certified" : " · not certified"}</div>
      <div><span class="muted small">Detected violations</span><br>${int(rd.detected_violations)}</div>
      <div><span class="muted small">Pending decisions</span><br>${int((rd.pending_review_items || []).length)} review items · ${int(pendDesign.length)} design approvals</div>
      <div><span class="muted small">Unsupported contexts</span><br>${int(rd.unsupported_contexts)} ${rd.unsupported_acknowledged ? "(acknowledged)" : "(not acknowledged)"}</div>
      <div><span class="muted small">Approval binding</span><br>${esc(rd.approval_binding)}</div>
      <div><span class="muted small">Independent fresh-page verification</span><br>${ver.run ? (ver.passed ? tag("passed", "good") : tag("failed", "bad")) : "not run (blocked earlier)"}</div>
    </div></details>
  </div>`;
}
function technicalHTML(job, s) {
  const o = s.options, pw = s.power, wp = pw.worker_full_render_mw_per_px || {};
  return `<details class="technical"><summary>Technical details · objectives, solver and audit</summary>
  <h3>Objectives and engine values</h3>
  ${table([{ label: "Quantity", render: (r) => r[0] }, { label: "Value", num: true, render: (r) => r[1] }, { label: "Source", render: (r) => `<span class="muted small">${r[2]}</span>` }], [
    ["Strategy", `${esc(OBJ[o.objective])}; ${esc(POL[o.policy])}; role budget ${int(o.role_budget)}; grouping ${o.group_roles ? "on" : "off"}`, "request"],
    ["Solver", `${esc(s.solver.status ?? "—")}${s.solver.certified ? " (certified)" : ""}, ${fmt(s.solver.solve_s, 2)} s`, "engine solver record"],
    ["Loop iterations / engine wall time", `${int(s.iterations)} / ${fmt(s.engine_wall_s, 1)} s`, "engine"],
    ["Editable roles", int(s.solver.editable_roles), "engine"],
    ["Worst-case simulated CVD separation of the optimized page", `${fmt(s.worst_case_cvd_de00, 2)} ΔE00`, "engine (rendered audit)"],
    ["Fidelity deviation", `${fmt(s.fidelity_de00, 2)} ΔE00`, "engine"],
    ["Encoded objective vector", s.objectives_encoded ? `<span class="mono">(${s.objectives_encoded.map(int).join(", ")})</span>` : "—", "engine; integer encodings of this instance"],
    ["Modeled power, optimized full render", pw.engine_full_render_mw_per_px == null ? "—" : `${fmt(uw(pw.engine_full_render_mw_per_px), 4)} µW/px`, "engine"],
    ["Modeled power, original full render", wp.original == null ? "—" : `${fmt(uw(wp.original), 4)} µW/px`, "worker: same PowerTutor function on the engine's original render"],
    ["Modeled power change (full render)", wp.original && pw.engine_full_render_mw_per_px != null ? pct((pw.engine_full_render_mw_per_px / wp.original - 1) * 100, 2) : "—", "derived"],
    ["Engine vs worker full-render power (optimized)", wp.optimized == null || pw.engine_full_render_mw_per_px == null ? "—" : (wp.optimized === pw.engine_full_render_mw_per_px ? tag("identical", "good") : tag(`differs by ${fmt(uw(Math.abs(wp.optimized - pw.engine_full_render_mw_per_px)), 6)} µW/px`, "warn")), "consistency check"],
    ["Encoded power objective (integer)", int(pw.encoded_objective), "engine; area approximation, instance-specific scale"],
    ["Optimized pixel coverage", s.optimized_pixel_coverage == null ? "—" : `${fmt(s.optimized_pixel_coverage * 100, 1)}%`, "engine"],
  ])}
  <p class="muted small">All power values are model estimates for the historical HTC Nexus One PowerTutor model at brightness 255, not measurements.</p>
  <h3>Contrast and structure</h3>
  ${table([{ label: "Check", render: (r) => r[0] }, { label: "Result", num: true, render: (r) => r[1] }], [
    ["Contexts below threshold on the original render", int((s.contrast.initial_detected || []).length)],
    ["Contexts below threshold after optimization", int((s.contrast.final_detected || []).length)],
    ["Supported contexts audited / compiled contexts satisfied", s.contrast.render_verification ? `${int(s.contrast.render_verification.supported_contexts)} / ${int(s.contrast.render_verification.compiled_contexts_satisfied)}` : "—"],
    ["Quarantined contexts", int((s.contrast.quarantined || []).length)],
    ["Structure preserved (markup, text, geometry, canvas)", s.contrast.render_verification ? (s.contrast.render_verification.structure_preserved ? tag("yes", "good") : tag("no", "bad")) : "—"],
    ["Critical semantic regressions", int(s.semantic.critical_regressions)],
    ["Uncertain semantic regressions", int(s.semantic.uncertain_regressions)],
    ["High-confidence / uncertain relations", `${int(s.semantic.high_confidence)} / ${int(s.semantic.uncertain)}`],
  ])}
  ${(s.contrast.initial_detected || []).length ? `<details><summary>Original contexts below threshold</summary>${table([
    { label: "Element", render: (v) => `<code>${esc(v.path)}</code>` }, { label: "Ratio", num: true, render: (v) => fmt(v.ratio, 2) }, { label: "Required", num: true, render: (v) => fmt(v.threshold, 1) }], s.contrast.initial_detected)}</details>` : ""}
  ${(s.semantic.audit_high || []).length ? `<details><summary>Audited high-confidence relations</summary>${table([
    { label: "Property", render: (r) => `<span class="mono">${esc(r.property)}</span>` }, { label: "States", render: (r) => esc((r.states || []).join(" vs ")) },
    { label: "Original ΔE00", num: true, render: (r) => fmt(r.original_robust_de00, 2) }, { label: "Rendered ΔE00", num: true, render: (r) => fmt(r.rendered_robust_de00, 2) },
    { label: "Status", render: (r) => esc(r.status) }], s.semantic.audit_high)}</details>` : ""}
  <p class="muted small">Contrast checks cover supported, rendered contexts only; this is not a WCAG conformance audit.</p>
  <h3>Solver record, status codes and fingerprints</h3><div>
    <p class="small">Engine status <span class="mono">${esc(s.engine_status)}</span> · solver <span class="mono">${esc(s.solver.status ?? "—")}</span> · attempts ${esc(JSON.stringify(s.solver.solver_attempts ?? []))}</p>
    <p class="small">Result <span class="mono">${esc(s.fingerprints?.result ?? "—")}</span> · source <span class="mono">${esc((s.fingerprints?.source_sha256 ?? "").slice(0, 16))}</span> · configuration <span class="mono">${esc((job.params.config_sha256 ?? "").slice(0, 16))}</span></p>
    <p class="small">Loop history: ${esc(JSON.stringify(s.history ?? []))}</p></div>
  </details>`;
}

// ------------------------------------------------------------------ 5 Compare, 7 unsupported list
function unsupportedHTML(s) {
  return `<h3>Unsupported contexts</h3>${(s.unsupported_contexts || []).length ? table([
    { label: "Reason", render: (u) => esc(u.reason) }, { label: "Count", num: true, render: (u) => int(u.count) },
    { label: "Example", render: (u) => `<code>${esc((u.example_paths || [])[0] ?? "")}</code>` }], s.unsupported_contexts) : notice("No unsupported contexts.")}`;
}

function categoricalHTML(s) {
  if (!(s.categorical ?? []).length) return (s.options?.categorical_groups ?? []).length ? "" : '<p class="small muted">No colour groups were confirmed for this run, so no categorical separation rules were applied.</p>';
  return `<h3>Confirmed colour groups</h3>${s.categorical.map((g) => {
    const below = g.pairs.filter((p) => p.after_de00 != null && p.after_de00 < g.floor_de00 - 1e-6).length;
    const worst = (k) => Math.min(...g.pairs.map((p) => p[k] ?? Infinity));
    return `<p class="small"><strong>${esc(g.name)}</strong>: worst pair ${fmt(worst("before_de00"), 2)} → ${fmt(worst("after_de00"), 2)} ΔE00 (minimum over normal, protan, deutan and tritan simulation);
      ${below ? tag(`${below} pair${below === 1 ? "" : "s"} below ${fmt(g.floor_de00, 0)} ΔE00`, "bad") : tag(`every pair at least ${fmt(g.floor_de00, 0)} ΔE00`, "good")}</p>
    ${(g.visibility ?? []).length ? `<p class="small">Visibility against backgrounds: lowest contrast ${fmt(Math.min(...g.visibility.map((v) => v.before_ratio)), 2)} → ${fmt(Math.min(...g.visibility.map((v) => v.after_ratio ?? Infinity)), 2)} : 1;
      ${g.visibility.some((v) => v.after_ratio != null && v.after_ratio < v.floor - 1e-6) ? tag("a colour lost visibility", "bad") : tag("no colour became less visible (floor: min(3:1, original))", "good")}</p>` : ""}
    <details class="technical"><summary>All ${g.pairs.length} pairs</summary>${table([
      { label: "Colours (original)", render: (p) => `<span class="palette-strip">${p.colors.map((c) => sw(c)).join("")}</span>` },
      { label: "Before (ΔE00)", num: true, render: (p) => fmt(p.before_de00, 2) },
      { label: "Colours (optimized)", render: (p) => (p.after_colors.every(Boolean) ? `<span class="palette-strip">${p.after_colors.map((c) => sw(c)).join("")}</span>` : "no palette") },
      { label: "After (ΔE00)", num: true, render: (p) => fmt(p.after_de00, 2) }], g.pairs, "scroll")}</details>`;
  }).join("")}`;
}

// ------------------------------------------------------------------ 3 Results
function worstPair(g, k) {
  const v = g.pairs.map((p) => p[k]).filter((x) => x != null);
  return v.length ? Math.min(...v) : null;
}
function explainHTML(s, changedColours) {
  const groups = s.categorical ?? [];
  if (!Object.keys(s.palette ?? {}).length) return "";
  if (!changedColours) return `<p class="explain">No colour was changed. The original palette already satisfies every rule${groups.length ? ", including the confirmed task colours," : ""} and the goal is the smallest design change, so the optimized page is identical to the original.</p>`;
  const parts = groups.map((g) => {
    const b = worstPair(g, "before_de00"), a = worstPair(g, "after_de00");
    if (b >= g.floor_de00) return `${esc(g.name)} were already distinguishable (worst pair ${fmt(b, 2)} ΔE00); their changes, if any, come from other rules.`;
    return `${esc(g.name)} were hard to tell apart (worst pair ${fmt(b, 2)} ΔE00); every pair is now at least ${fmt(g.floor_de00, 0)} ΔE00 apart under all four vision modes (worst pair ${fmt(a, 2)} ΔE00)${a - b < 1 ? ", a subtle improvement" : ""}.`;
  });
  return `<p class="explain">${changedColours} colour${changedColours === 1 ? " was" : "s were"} changed. ${parts.join(" ") || "No task colour group was confirmed, so only the detected relations and contrast rules were applied."}</p>`;
}
function swatchHTML(s, vision) {
  const rows = s.swatches ?? [];
  if (!rows.length) return "";
  return `<div class="big-swatches" aria-label="Original and optimized colours, ${esc(VLABEL[vision])}">${rows.map((r) => {
    const v = r.views?.[vision] ?? { before: r.before, after: r.after };
    return `<div class="bsw"><span class="bsw-pair"><span class="bsw-chip" style="background:${esc(v.before)}" title="original ${esc(r.before)}"></span><span aria-hidden="true">→</span><span class="bsw-chip" style="background:${esc(v.after)}" title="optimized ${esc(r.after)}"></span></span>
      <small class="mono">${esc(r.before)}${r.after !== r.before ? ` → ${esc(r.after)}` : " (kept)"}</small></div>`;
  }).join("")}</div><p class="muted small">Swatches show ${vision === "normal" ? "the actual colours" : `the colours as simulated for ${esc(VLABEL[vision].toLowerCase())} vision`}${(s.categorical ?? []).length ? " of the confirmed task colours" : " that changed"}.</p>`;
}
function resultsHTML(job, s, vision, av) {
  let html = `<h2>Results</h2>${statusPanel(job)}`;
  if (job.params.mode !== "optimize") return html + notice("Run an optimization first.");
  if (!job.status.final) return html + notice("The optimization is running. Results appear here when it finishes.");
  if (!s) return html + notice(`No optimization result was produced (${esc(job.status.outcome)}). ${job.analysis?.load?.blocked_hosts?.length ? `Blocked: ${job.analysis.load.blocked_hosts.map(esc).join(", ")}.` : ""}
    <a href="${href(job.id, "select")}">Inspect the analysis</a>.`, "error");
  const pw = s.power, wp = pw.worker_full_render_mw_per_px || {};
  const hasPalette = Object.keys(s.palette || {}).length > 0;
  const changed = hasPalette ? Object.entries(s.palette).filter(([k, v]) => s.original_roles[k] && (s.original_roles[k].hex.toLowerCase() !== v.hex.toLowerCase() || (s.original_roles[k].opacity ?? 1) !== v.alpha)) : [];
  const changedColours = new Set(changed.map(([k]) => s.original_roles[k].hex.toLowerCase())).size;
  const powerChange = wp.original && pw.engine_full_render_mw_per_px != null ? pct((pw.engine_full_render_mw_per_px / wp.original - 1) * 100, 2) : "—";
  const groups = s.categorical ?? [];
  const task = groups.length ? groups.map((g) => `<div><span>Task separation · ${esc(g.name)}</span><strong>${fmt(worstPair(g, "before_de00"), 2)} → ${fmt(worstPair(g, "after_de00"), 2)} ΔE00</strong></div>`).join("")
    : `<div><span>Task separation</span><strong>no group confirmed</strong></div>`;
  return html + `<section class="result-hero">
    ${bannerHTML(s)}
    ${explainHTML(s, changedColours)}
    <div class="controls"><div class="control"><span>Vision mode (previews and swatches)</span>${seg("vision", VIS.map((v) => ({ value: v, label: VLABEL[v] })), vision)}</div></div>
    <div class="grid-2 preview-grid big-previews">${visionFigure(job.id, "original-render", "Original", vision, job.files)}${hasPalette ? visionFigure(job.id, "optimized-render", "Optimized", vision, job.files) : `<figure class="render">${notice("No optimized palette was produced, so there is no optimized render.")}</figure>`}</div>
    ${swatchHTML(s, vision)}
    <div class="result-metrics">${task}
      <div><span>Changed colours</span><strong>${int(changedColours)}</strong></div>
      <div><span>Design deviation</span><strong>${fmt(s.fidelity_de00, 2)} ΔE00</strong></div>
      <div><span>Modeled OLED power change</span><strong>${powerChange}</strong></div></div>
    <p class="muted small">Task separation is the worst pair among the colours you confirmed, as the minimum over normal, protan, deutan and tritan simulation.
      Separately, the engine's general objective (worst-case separation over all detected relations) is ${fmt(s.worst_case_cvd_de00, 2)} ΔE00.
      Power is a historical OLED model estimate, not a measurement.</p>
    ${categoricalHTML(s)}
    ${readinessHTML(s)}
    ${guideHTML(job, s)}
  </section>
  <section id="review-sec" class="result-section">${reviewHTML(job, s)}</section>
  <section id="verify-sec" class="result-section">${approvalsHTML(job, s)}${unsupportedHTML(s)}</section>
  <section id="export-sec" class="result-section">${exportHTML(job, s)}<p class="next"><a class="plain-link" href="#/optimization">Optimize another interface →</a></p></section>
  ${technicalHTML(job, s)}
  ${changed.length ? `<details class="technical"><summary>All palette changes (${changed.length} roles)</summary>${table([
    { label: "Role", render: ([k]) => `<span class="mono">${esc(k)}</span>` }, { label: "Property", render: ([k]) => `<span class="mono">${esc(s.original_roles[k].property)}</span>` },
    { label: "Original", render: ([k]) => `<span class="swatch-cell">${sw(s.original_roles[k].hex)}<span class="mono">${esc(s.original_roles[k].hex)}</span></span>` },
    { label: "Optimized", render: ([, v]) => `<span class="swatch-cell">${sw(v.hex)}<span class="mono">${esc(v.hex)}</span>${v.alpha < 1 ? ` α ${fmt(v.alpha, 2)}` : ""}</span>` }], changed, "scroll")}</details>` : ""}`;
}
