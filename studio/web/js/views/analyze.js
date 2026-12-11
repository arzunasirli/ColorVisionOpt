import { esc, fmt, int, notice, errorBox, seg, table, sw } from "../util.js";
import { api, sourcePicker, poll, statusPanel, bindCancel, graphSVG, visionFigure } from "../live.js";
import { go } from "../app.js";

const VIS = ["normal", "protanopia", "deuteranopia", "tritanopia"];
const VLABEL = { normal: "Normal vision", protanopia: "Protan", deuteranopia: "Deutan", tritanopia: "Tritan" };

export default async function analyze(host, params, { isCurrent }) {
  const jobId = params.get("job");
  const vision = VIS.includes(params.get("vision")) ? params.get("vision") : "normal";
  host.innerHTML = `
  <header class="page">
    <h1>Interface analyzer <span class="precomputed live-badge">Live engine</span></h1>
    <p class="lede">Loads an interface in an isolated headless browser and shows what the accepted analyzer detects: semantic colour roles, their
      original colours, graph relations, contrast contexts, review items and every unsupported element. No colours are changed here.</p>
  </header>
  ${jobId ? `<div id="job"></div>` : ""}
  <details class="newjob" ${jobId ? "" : "open"}><summary>Analyze another interface</summary>
  <div class="grid-2 top-form"><div id="picker"></div>
    <div><button type="button" class="primary" id="go">Analyze interface</button><div id="submit-msg"></div></div></div>
  </details>
  ${jobId ? "" : `<div id="job"></div>`}`;
  const read = await sourcePicker(host.querySelector("#picker"));
  host.querySelector("#go").addEventListener("click", async () => {
    const msg = host.querySelector("#submit-msg");
    try {
      const { id } = await api("api/jobs", { mode: "analyze", source: await read() });
      go("analyze", { job: id });
    } catch (e) {
      if (msg?.isConnected) msg.innerHTML = errorBox(`${e.outcome ? `${e.outcome}: ` : ""}${e.message}`);
    }
  });
  if (!jobId) {
    host.querySelector("#job").innerHTML = notice("Choose a bundled example or local files and run the analyzer.");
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
  const a = job.analysis;
  let html = statusPanel(job);
  if (!job.status.final) { box.innerHTML = html; return; }
  if (job.params.mode !== "analyze") html += notice(`This job is an optimization run. <a href="#/lab?job=${esc(job.id)}">Open it in the optimization lab</a>.`);
  if (!a) { box.innerHTML = html + notice("No analysis was produced for this job.", "error"); return; }
  const ld = a.load;
  if (ld.blocked_hosts.length) {
    html += notice(`<strong>Blocked requests:</strong> ${ld.blocked_hosts.map((h) => `<code>${esc(h)}</code>`).join(", ")}.
      ${ld.font_only_blocked ? "Only external web fonts were blocked; the page was analysed with local fallback fonts, as in the accepted loaders." : "<code>cvo-local.test</code> means a file referenced by the page is missing from the input."}`, ld.font_only_blocked ? "" : "error");
  }
  if (ld.script_errors?.length) html += notice(`<strong>Script errors:</strong> ${ld.script_errors.map(esc).join("; ")}`, "error");
  if (a.preflight) {
    const p = a.preflight;
    html += `<p class="small">Preflight: ${int(p.elements)} DOM elements (limit ${int(p.limits.elements)}), scroll height ${int(p.scroll_height)} px (limit ${int(p.limits.scroll_height)}).
      ${p.exceeded.length ? `<strong>Exceeded: ${esc(p.exceeded.join(", "))}</strong>` : "Within the analyzer's resource limits."}</p>`;
  }
  if (!a.graph) { box.innerHTML = html; return; }
  const g = a.graph, sem = a.semantic;
  const fixed = g.nodes.filter((n) => !n.editable), flagged = g.nodes.filter((n) => n.flags?.length), ctxFlag = g.contexts.filter((c) => c.flags?.length);
  const p5 = sem.review_groups.filter((x) => x.category === "P5_UNMEASURABLE");
  html += `
  <div class="stats">
    <div class="stat"><b>${g.nodes.length}</b><span>colour roles (${g.nodes.length - fixed.length} editable, ${fixed.length} fixed)</span></div>
    <div class="stat"><b>${g.edges.length}</b><span>separation relations (${g.edges.filter((e) => e.critical).length} critical)</span></div>
    <div class="stat"><b>${g.contexts.length}</b><span>contrast contexts</span></div>
    <div class="stat"><b>${sem.high_confidence.length} / ${sem.review_items}</b><span>high-confidence semantic relations / review items</span></div>
    <div class="stat"><b>${g.warnings.length + flagged.length + ctxFlag.length + p5.length}</b><span>unsupported or flagged elements</span></div>
  </div>
  <h2>Original render</h2>
  <div class="controls"><div class="control"><span>Vision</span>${seg("vision", VIS.map((v) => ({ value: v, label: VLABEL[v] })), vision)}</div></div>
  <div class="render-single">${visionFigure(job.id, "original", "Original page", vision, job.files)}</div>
  <p class="muted small">Full-page screenshot taken by the engine browser; simulated views use the project's Machado protan/deutan and Brettel tritan implementation.</p>

  <h2>Extracted colour-role graph</h2>
  <div class="split"><div class="plot graph" id="graph"></div>
  <div class="small"><p><strong>Reading the graph.</strong> Each circle is a detected role filled with its original colour. Solid lines are separation relations
    (thick blue: critical); dashed lines join contrast-context foreground and background. A dashed red outline marks a fixed or flagged role.</p>
    <p>Hover a role for its property, colour and counts.</p></div></div>

  <h2>Colour roles</h2>
  ${table([
    { label: "Role", render: (n) => `<span class="mono">${esc(n.id)}</span>` },
    { label: "Kind", render: (n) => esc(n.kind + (n.subtype ? ` (${n.subtype})` : "")) },
    { label: "Property", render: (n) => `<span class="mono">${esc(n.property)}</span>` },
    { label: "Original colour", render: (n) => `<span class="swatch-cell">${sw(n.hex)}<span class="mono">${esc(n.hex)}</span>${n.opacity != null && n.opacity < 1 ? ` α ${fmt(n.opacity, 2)}` : ""}</span>` },
    { label: "Occurrences", num: true, render: (n) => int(n.occurrences) },
    { label: "Editable", render: (n) => (n.editable ? "yes" : '<span class="tag warn">fixed</span>') },
    { label: "Flags", render: (n) => esc((n.flags || []).join(", ") || "—") },
  ], g.nodes, "scroll")}

  <h2>Relations</h2>
  <h3>Separation relations from extraction</h3>
  ${table([
    { label: "Roles", render: (e) => `<span class="mono">${esc(e.left)} – ${esc(e.right)}</span>` },
    { label: "Kind", render: (e) => esc(e.kind) }, { label: "Critical", render: (e) => (e.critical ? "yes" : "no") },
    { label: "Confidence", render: (e) => esc(e.confidence) },
  ], g.edges, "scroll")}
  <h3>High-confidence semantic state relations</h3>
  ${sem.high_confidence.length ? table([
    { label: "Property", render: (r) => `<span class="mono">${esc(r.property)}</span>` },
    { label: "States", render: (r) => esc((r.states || []).join(" vs ")) },
    { label: "Original robust ΔE00", num: true, render: (r) => fmt(r.original_robust_de00, 2) },
    { label: "Reason", render: (r) => esc(r.reason) },
  ], sem.high_confidence, "scroll") : notice("No high-confidence state relations were detected.")}

  <h2>Contrast contexts</h2>
  ${table([
    { label: "Context", render: (c) => `<span class="mono">${esc(c.id)}</span>` },
    { label: "Foreground", render: (c) => `<span class="swatch-cell">${sw(byHex(g, c.foreground))}<span class="mono">${esc(c.foreground)}</span></span>` },
    { label: "Background", render: (c) => `<span class="swatch-cell">${sw(byHex(g, c.background))}<span class="mono">${esc(c.background)}</span></span>` },
    { label: "Required ratio", num: true, render: (c) => fmt(c.minimum_ratio, 1) },
    { label: "Confidence", render: (c) => esc(c.confidence) },
    { label: "Flags", render: (c) => esc((c.flags || []).join(", ") || "—") },
  ], g.contexts, "scroll")}
  <p class="muted small">Measured ratios are produced by the optimization run's render audit.</p>

  <h2>Review items (read-only)</h2>
  ${sem.review_groups.length ? table([
    { label: "Group", render: (x) => `<span class="mono">${esc(x.group_id)}</span>` },
    { label: "Category", render: (x) => esc(x.category) }, { label: "Items", num: true, render: (x) => int(x.size) },
    { label: "Roles", render: (x) => `<span class="mono">${esc((x.roles || []).join(", ") || "—")}</span>` },
    { label: "Evidence", render: (x) => esc((x.evidence || []).join("; ")) },
    { label: "Proposed constraint", render: (x) => esc(x.proposed_constraint ? `${x.proposed_constraint.type}${x.proposed_constraint.floor ? `, floor ${x.proposed_constraint.floor}` : ""}` : "—") },
  ], sem.review_groups, "scroll") : notice("No review items.")}

  <h2>Unsupported and flagged content</h2>
  ${g.warnings.length ? table([{ label: "Reason", render: (w) => esc(w.reason) }, { label: "Element path", render: (w) => `<code>${esc(w.path)}</code>` }], g.warnings, "scroll") : notice("The extractor reported no unsupported elements.")}
  ${flagged.length ? `<p class="small">${flagged.length} roles carry extraction flags; ${fixed.length} roles are fixed (not editable).</p>` : ""}
  ${ctxFlag.length ? `<p class="small">${ctxFlag.length} contrast contexts carry flags.</p>` : ""}
  ${p5.length ? `<p class="small">${p5.length} review groups are unmeasurable (P5).</p>` : ""}
  <p class="muted small">Source fingerprint <span class="mono">${esc(a.source_sha256?.slice(0, 16))}</span>. Unsupported elements are listed, never silently ignored; they keep their original colours.</p>`;
  box.innerHTML = html;
  graphSVG(box.querySelector("#graph"), g);
  box.querySelectorAll('[data-seg="vision"] button').forEach((b) => b.addEventListener("click", () => go("analyze", { job: job.id, vision: b.dataset.value })));
}

const byHex = (g, id) => g.nodes.find((n) => n.id === id)?.hex ?? "#ffffff";
