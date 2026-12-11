import { esc, fmt, int, pct, notice, errorBox, seg, table, sw, tag } from "../util.js";
import { api, sourcePicker, poll, statusPanel, bindCancel, visionFigure, outcomeTag } from "../live.js";
import { go } from "../app.js";

const VIS = ["normal", "protanopia", "deuteranopia", "tritanopia"];
const VLABEL = { normal: "Normal vision", protanopia: "Protan", deuteranopia: "Deutan", tritanopia: "Tritan" };
const OBJ = { minimum_deviation: "Minimum design deviation", separation_first: "Maximum separation (separation first)" };
const POL = { F5: "Standard semantic floors (F5)", P: "Strict preservation (P)" };
const uw = (mw) => (mw == null ? null : mw * 1000);

export default async function lab(host, params, { isCurrent }) {
  const jobId = params.get("job");
  const vision = VIS.includes(params.get("vision")) ? params.get("vision") : "normal";
  host.innerHTML = `
  <header class="page">
    <h1>Optimization lab <span class="precomputed live-badge">Live engine</span></h1>
    <p class="lede">Runs the accepted release-patch repair pipeline on one interface: certified MILP recolouring, rendered contrast and semantic audits,
      result-bound readiness and an independent fresh-page verifier. Results are read-only in this stage; nothing is approved or exported.</p>
  </header>
  ${jobId ? `<div id="job"></div>` : ""}
  <details class="newjob" ${jobId ? "" : "open"}><summary>Start a new optimization</summary>
  <div class="grid-2 top-form">
    <div id="picker"></div>
    <fieldset class="source"><legend>Strategy supported by the live engine</legend>
      <div class="control"><span>Objective order</span>${seg("objective", Object.entries(OBJ).map(([v, l]) => ({ value: v, label: l })), "minimum_deviation")}</div>
      <p class="muted small">Lexicographic order of the certified solve: fidelity first then separation, or separation first then fidelity; modeled power is last in both.</p>
      <div class="control"><span>Semantic policy</span>${seg("policy", Object.entries(POL).map(([v, l]) => ({ value: v, label: l })), "F5")}</div>
      <p class="muted small">F5 enforces detected semantic floors; P is stricter. An infeasible P result is reported as infeasible — it never falls back to F5.</p>
      <div class="controls">
        <label class="control"><span>Editable role budget</span><input type="number" id="budget" min="8" max="256" step="1" value="64"></label>
        <label class="control checkbox"><input type="checkbox" id="grouping"> Safe role grouping</label>
      </div>
      <p class="muted small">If more roles are editable than the budget allows, the engine abstains rather than dropping roles. Safe grouping only merges identical non-semantic paints.
        Minimum-power and balanced selections exist only in the <a href="#/pareto">precomputed Pareto explorer</a>; the live engine does not implement them.</p>
      <button type="button" class="primary" id="go">Run optimization</button><div id="submit-msg"></div>
    </fieldset>
  </div>
  </details>
  ${jobId ? "" : `<div id="job"></div>`}
  <h2>Recent jobs</h2><div id="recent"></div>`;
  const read = await sourcePicker(host.querySelector("#picker"));
  const choice = { objective: "minimum_deviation", policy: "F5" };
  host.querySelectorAll("fieldset [data-seg] button").forEach((b) => b.addEventListener("click", () => {
    const g = b.closest("[data-seg]");
    choice[g.dataset.seg] = b.dataset.value;
    g.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  }));
  host.querySelector("#go").addEventListener("click", async () => {
    const msg = host.querySelector("#submit-msg");
    if (msg) msg.innerHTML = "";
    try {
      const options = { ...choice, role_budget: Number(host.querySelector("#budget").value), group_roles: host.querySelector("#grouping").checked };
      if (!Number.isInteger(options.role_budget)) throw new Error("The role budget must be a whole number.");
      const { id } = await api("api/jobs", { mode: "optimize", source: await read(), options });
      go("lab", { job: id });
    } catch (e) {
      if (msg?.isConnected) msg.innerHTML = errorBox(`${e.outcome ? `${e.outcome}: ` : ""}${e.message}`);
    }
  });
  api("api/jobs").then((jobs) => {
    const rec = host.querySelector("#recent");
    if (!rec || !isCurrent()) return;
    rec.innerHTML = jobs.length ? table([
      { label: "Job", render: (j) => `<a class="mono" href="#/${j.mode === "analyze" ? "analyze" : "lab"}?job=${esc(j.id)}">${esc(j.id)}</a>` },
      { label: "Mode", render: (j) => esc(j.mode) }, { label: "Source", render: (j) => esc(j.label) },
      { label: "Outcome", render: (j) => (j.status.final ? outcomeTag(j.status.outcome) : `${esc(j.status.state)} — ${esc(j.status.phase)}`) },
      { label: "Started", render: (j) => esc(new Date(j.created * 1000).toLocaleTimeString("en-GB")) },
    ], jobs.slice(0, 10)) : notice("No jobs yet.");
  }).catch((e) => { const rec = host.querySelector("#recent"); if (rec && isCurrent()) rec.innerHTML = errorBox(e.message); });

  if (!jobId) {
    host.querySelector("#job").innerHTML = notice("Choose an interface and a strategy, then run the optimization.");
    return;
  }
  const box = host.querySelector("#job");
  await new Promise((resolve) => {
    poll(jobId, (job, err) => {
      if (err) { box.innerHTML = errorBox(err.message); return resolve(); }
      render(box, job, vision);
      bindCancel(box, jobId);
      if (job.status.final) resolve();
    }, isCurrent);
  });
}

function render(box, job, vision) {
  let html = `<h2>Live result</h2>${statusPanel(job)}`;
  const s = job.summary;
  if (!job.status.final) { box.innerHTML = html; return; }
  if (job.params.mode !== "optimize") { box.innerHTML = html + notice(`This is an analysis job. <a href="#/analyze?job=${esc(job.id)}">Open it in the analyzer</a>.`); return; }
  if (!s) {
    box.innerHTML = html + notice(`No optimization result was produced (${esc(job.status.outcome)}). ${job.analysis?.load?.blocked_hosts?.length ? `Blocked: ${job.analysis.load.blocked_hosts.map(esc).join(", ")}.` : ""}
      <a href="#/analyze?job=${esc(job.id)}">Inspect the analysis</a>.`, "error");
    return;
  }
  const rd = s.readiness, o = s.options, pw = s.power, wp = pw.worker_full_render_mw_per_px || {};
  const hasPalette = s.palette && Object.keys(s.palette).length > 0;
  const changed = hasPalette ? Object.entries(s.palette).filter(([k, v]) => s.original_roles[k] && (s.original_roles[k].hex !== v.hex || (s.original_roles[k].opacity ?? 1) !== v.alpha)) : [];
  const ver = rd.independent_verification || { run: false };
  const pendDesign = rd.pending_design_approvals || [];
  html += `
  <div class="readiness ${rd.ready_to_apply ? "ok" : "blocked"}" id="readiness">
    <div class="ready-head">${rd.ready_to_apply ? tag("Engine reports ready to apply", "good") : tag("Not ready to apply", "bad")}
      <span class="muted small">Readiness is decided by the engine; this stage submits no approvals.</span></div>
    ${s.abstain_reason ? `<p class="small"><strong>Engine abstained:</strong> ${esc(s.abstain_reason)}. No constraint was relaxed and no palette was produced.</p>` : ""}
    ${s.engine_status === "INFEASIBLE" ? `<p class="small"><strong>Infeasible:</strong> the requested constraints cannot all be satisfied; the engine did not relax any of them.</p>` : ""}
    <ul>${(rd.blocking_reasons || []).map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
    <div class="indicators">
      <div><span class="muted small">Solver / loop status</span><br>${outcomeTag(rd.solver_status)}${rd.certified ? " · MILP certified" : " · not certified"}</div>
      <div><span class="muted small">Detected violations</span><br>${int(rd.detected_violations)}</div>
      <div><span class="muted small">Pending decisions</span><br>${int((rd.pending_review_items || []).length)} review items · ${int(pendDesign.length)} design approvals</div>
      <div><span class="muted small">Unsupported contexts</span><br>${int(rd.unsupported_contexts)} ${rd.unsupported_acknowledged ? "(acknowledged)" : "(not acknowledged)"}</div>
      <div><span class="muted small">Approval binding</span><br>${esc(rd.approval_binding)}</div>
      <div><span class="muted small">Independent fresh-page verification</span><br>${ver.run ? (ver.passed ? tag("passed", "good") : tag("failed", "bad")) : "not run (blocked earlier)"}</div>
    </div>
  </div>

  <h2>Renders</h2>
  <div class="controls"><div class="control"><span>Vision</span>${seg("vision", VIS.map((v) => ({ value: v, label: VLABEL[v] })), vision)}</div></div>
  <div class="grid-2">${visionFigure(job.id, "original-render", "Original", vision, job.files)}${hasPalette ? visionFigure(job.id, "optimized-render", "Optimized", vision, job.files) : `<figure class="render">${notice("No optimized palette was produced, so there is no optimized render.")}</figure>`}</div>
  <p class="muted small">Renders produced by the engine during this job; simulated views use the project's existing CVD implementation and are not human perception.</p>

  <h2>Objectives and engine values</h2>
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

  <h2>Contrast and structure</h2>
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
    { label: "Element", render: (v) => `<code>${esc(v.path)}</code>` }, { label: "Ratio", num: true, render: (v) => fmt(v.ratio, 2) }, { label: "Required", num: true, render: (v) => fmt(v.threshold, 1) },
  ], s.contrast.initial_detected)}</details>` : ""}
  ${(s.semantic.audit_high || []).length ? `<details><summary>Audited high-confidence relations</summary>${table([
    { label: "Property", render: (r) => `<span class="mono">${esc(r.property)}</span>` }, { label: "States", render: (r) => esc((r.states || []).join(" vs ")) },
    { label: "Original ΔE00", num: true, render: (r) => fmt(r.original_robust_de00, 2) }, { label: "Rendered ΔE00", num: true, render: (r) => fmt(r.rendered_robust_de00, 2) },
    { label: "Status", render: (r) => esc(r.status) },
  ], s.semantic.audit_high)}</details>` : ""}
  <p class="muted small">Contrast checks cover supported, rendered contexts only; this is not a WCAG conformance audit.</p>

  <h2>Palette changes</h2>
  ${hasPalette ? (changed.length ? table([
    { label: "Role", render: ([k]) => `<span class="mono">${esc(k)}</span>` },
    { label: "Property", render: ([k]) => `<span class="mono">${esc(s.original_roles[k].property)}</span>` },
    { label: "Original", render: ([k]) => `<span class="swatch-cell">${sw(s.original_roles[k].hex)}<span class="mono">${esc(s.original_roles[k].hex)}</span></span>` },
    { label: "Optimized", render: ([, v]) => `<span class="swatch-cell">${sw(v.hex)}<span class="mono">${esc(v.hex)}</span>${v.alpha < 1 ? ` α ${fmt(v.alpha, 2)}` : ""}</span>` },
  ], changed, "scroll") : notice("The optimized palette keeps every original colour.")) : notice("No palette.")}

  <h2>Pending items (read-only in this stage)</h2>
  <h3>Review groups</h3>
  ${(s.review.groups || []).length ? table([
    { label: "Group", render: (g) => `<span class="mono">${esc(g.group_id)}</span>` }, { label: "Category", render: (g) => esc(g.category) },
    { label: "Items", num: true, render: (g) => int(g.size) }, { label: "Evidence", render: (g) => esc((g.evidence || []).join("; ")) },
    { label: "Proposed constraint", render: (g) => esc(g.proposed_constraint ? g.proposed_constraint.type : "—") },
    { label: "Decision", render: (g) => ((s.review.pending_group_ids || []).includes(g.group_id) ? tag("pending", "warn") : "decided") },
  ], s.review.groups, "scroll") : notice("No review items.")}
  <h3>Design changes needing approval</h3>
  ${(s.design_property_changes || []).length ? table([
    { label: "Role", render: (d) => `<span class="mono">${esc(d.role)}</span>` }, { label: "Change", render: (d) => esc(d.property) },
    { label: "Original", num: true, render: (d) => fmt(d.original_alpha, 2) }, { label: "Selected", num: true, render: (d) => fmt(d.selected_alpha, 2) },
    { label: "Approval", render: (d) => (pendDesign.includes(d.role) ? tag("pending", "warn") : "approved") },
  ], s.design_property_changes) : notice("No opacity or other design-property changes.")}
  <h3>Unsupported contexts</h3>
  ${(s.unsupported_contexts || []).length ? table([
    { label: "Reason", render: (u) => esc(u.reason) }, { label: "Count", num: true, render: (u) => int(u.count) },
    { label: "Example", render: (u) => `<code>${esc((u.example_paths || [])[0] ?? "")}</code>` },
  ], s.unsupported_contexts) : notice("No unsupported contexts.")}
  <p class="muted small">Result fingerprint <span class="mono">${esc(s.fingerprints?.result ?? "—")}</span>, source <span class="mono">${esc((s.fingerprints?.source_sha256 ?? "").slice(0, 16))}</span>.
    Approvals and CSS export are not available in this stage.</p>`;
  box.innerHTML = html;
  box.querySelectorAll('[data-seg="vision"] button').forEach((b) => b.addEventListener("click", () => go("lab", { job: job.id, vision: b.dataset.value })));
}
