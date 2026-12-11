// Shared helpers for the live engine views: API calls, source picker, job polling, status and graph rendering.
import { esc, fmt, int, notice, tooltip } from "./util.js";

export async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  let data = null;
  try { data = await r.json(); } catch { data = { error: `HTTP ${r.status}` }; }
  if (!r.ok) {
    const e = new Error(data.error || `HTTP ${r.status}`);
    e.status = r.status;
    e.outcome = data.outcome;
    throw e;
  }
  return data;
}

export const OUTCOME = {
  ANALYZED: ["Analysed", "good"],
  CONVERGED_NO_DETECTED_VIOLATIONS: ["Converged, no detected violations", "good"],
  REVIEW_REQUIRED: ["Review required", "warn"],
  INFEASIBLE: ["Infeasible — constraints cannot all be met; nothing was relaxed", "bad"],
  ABSTAINED: ["Abstained", "bad"],
  RESOURCE_LIMIT: ["Resource limit reached", "bad"],
  INCOMPLETE_LOAD: ["Page could not be loaded completely", "bad"],
  TIMEOUT: ["Timed out", "bad"],
  CANCELLED: ["Cancelled", "warn"],
  INTERNAL_ERROR: ["Internal error", "bad"],
  INVALID_CORRECTION: ["Confirmed colour not found on this page", "bad"],
};
export function outcomeTag(o) {
  const [label, kind] = OUTCOME[o] ?? [o ?? "—", "warn"];
  return `<span class="tag ${kind}" title="${esc(o ?? "")}">${esc(label)}</span>`;   // the raw status code is kept in the technical details
}

// ---------------------------------------------------------------- source picker
export async function sourcePicker(host) {
  const ex = await api("api/examples");
  host.innerHTML = `
    <fieldset class="source">
      <legend>Interface source</legend>
      <label class="radio"><input type="radio" name="src" value="example" checked> Bundled example
        <select id="example">${ex.map((e) => `<option value="${esc(e.id)}"${e.user_facing ? "" : " hidden"}>${esc(e.title)}</option>`).join("")}</select></label>
      <p class="muted small" id="example-note">${esc(ex.find((e) => e.user_facing)?.note ?? "")}</p>
      <label class="radio"><input type="radio" name="src" value="files"> Local files
        <input type="file" id="files" multiple accept=".html,.htm,.css" disabled></label>
      <p class="muted small">One HTML file plus its CSS files (flat names, UTF-8, at most 8 files and 2 MB). Archives, scripts from other hosts and
        external requests are refused; uploaded HTML is only rendered inside the isolated engine and never served back to the browser.</p>
    </fieldset>`;
  const sel = host.querySelector("#example"), files = host.querySelector("#files");
  sel.value = ex.find((e) => e.user_facing)?.id ?? sel.value;   // regression fixtures stay loadable but are not offered
  sel.addEventListener("change", () => (host.querySelector("#example-note").textContent = ex.find((e) => e.id === sel.value)?.note ?? ""));
  host.querySelectorAll('input[name="src"]').forEach((r) => r.addEventListener("change", () => {
    const f = host.querySelector('input[name="src"]:checked').value === "files";
    files.disabled = !f;
    sel.disabled = f;
  }));
  return async () => {
    if (host.querySelector('input[name="src"]:checked').value === "example") return { example: sel.value };
    if (!files.files.length) throw new Error("Choose an HTML file and its CSS files.");
    const out = {};
    for (const f of files.files) {
      if (f.size > 1024 * 1024) throw new Error(`${f.name} is larger than 1 MB.`);
      out[f.name] = await f.text();
    }
    return { files: out };
  };
}

// ---------------------------------------------------------------- polling and status
export function poll(id, onUpdate, isCurrent) {
  let stopped = false;
  const tick = async () => {
    if (stopped || !isCurrent()) return;
    try {
      const job = await api(`api/jobs/${id}`);
      onUpdate(job);
      if (job.status.final) return;
    } catch (e) {
      onUpdate(null, e);
      return;
    }
    setTimeout(tick, 800);
  };
  tick();
  return () => (stopped = true);
}

export function statusPanel(job) {
  const st = job.status, p = job.params;
  const running = !st.final;
  return `<div class="jobbar ${running ? "running" : ""}" id="jobbar" data-state="${esc(st.state)}" data-outcome="${esc(st.outcome ?? "")}">
    <div><span class="muted small">Source</span><br>${esc(p.label)}</div>
    <div><span class="muted small">State</span><br>${running ? `<span class="spinner" aria-hidden="true"></span> ${esc(st.state)} — ${esc(st.phase)}` : outcomeTag(st.outcome)}</div>
    <div><span class="muted small">Elapsed</span><br>${fmt(st.wall_s ?? st.elapsed_s, 1)} s</div>
    ${running ? `<div><button type="button" class="plain" id="cancel">Stop job</button></div>` : `<div><span class="muted small">Peak memory (worker + browser)</span><br>${fmt(st.group_peak_rss_mb, 0)} MB</div>`}
  </div>
  ${st.detail ? notice(esc(st.detail), ["TIMEOUT", "INTERNAL_ERROR", "RESOURCE_LIMIT", "INCOMPLETE_LOAD", "INVALID_CORRECTION"].includes(st.outcome) ? "error" : "") : ""}
  <details class="tech"><summary>Technical details</summary><p class="small">Job <span class="mono">${esc(job.id)}</span> · status code <span class="mono">${esc(st.outcome ?? st.state)}</span>${job.params.parent ? ` · parent <span class="mono">${esc(job.params.parent)}</span>` : ""}${job.params.source_job ? ` · analysed from <span class="mono">${esc(job.params.source_job)}</span>` : ""}</p></details>
  <p class="muted small">Limits: engine deadline ${fmt(p.engine_budget_s, 0)} s, wall clock ${fmt(p.wall_limit_s, 0)} s, memory ${int(p.memory_limit_mb)} MB; one job at a time.</p>`;
}

export function bindCancel(host, id) {
  host.querySelector("#cancel")?.addEventListener("click", () => api(`api/jobs/${id}/cancel`, {}).catch(() => {}));
}

// ---------------------------------------------------------------- views of stored renders
export function visionFigure(jobId, stem, label, vision, files) {
  const name = vision === "normal" ? `${stem}.png` : `${stem}-${vision}.png`;
  if (!files.includes(name)) return `<figure class="render">${notice(`No ${esc(vision)} render was produced for ${esc(label.toLowerCase())}.`)}</figure>`;
  return `<figure class="render"><img class="live" src="api/jobs/${esc(jobId)}/files/${esc(name)}" alt="${esc(label)}, ${esc(vision)}" data-file="${esc(name)}">
    <figcaption><span><strong>${esc(label)}</strong> · ${esc({ normal: "Normal vision", protanopia: "Protan (simulated)", deuteranopia: "Deutan (simulated)", tritanopia: "Tritan (simulated)" }[vision])}</span><span class="mono render-filename">${esc(name)}</span></figcaption></figure>`;
}

// ---------------------------------------------------------------- extracted graph
export function graphSVG(host, g) {
  const nodes = g.nodes, byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const kinds = [...new Set(nodes.map((n) => n.kind))];
  const W = 760, H = Math.max(520, Math.min(760, 140 + nodes.length * 12)), cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - 55;
  const pos = {};
  nodes.forEach((n, i) => {
    const a = (2 * Math.PI * i) / nodes.length - Math.PI / 2;
    pos[n.id] = [cx + R * Math.cos(a), cy + R * Math.sin(a)];
  });
  let s = "";
  for (const c of g.contexts) {
    const a = pos[c.foreground], b = pos[c.background];
    if (a && b) s += `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="#9aa3ad" stroke-width="1" stroke-dasharray="3 3"/>`;
  }
  for (const e of g.edges) {
    const a = pos[e.left], b = pos[e.right];
    if (a && b) s += `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${e.critical ? "var(--accent)" : "#56606b"}" stroke-width="${e.critical ? 2.5 : 1.2}"/>`;
  }
  for (const n of nodes) {
    const [x, y] = pos[n.id];
    const flagged = n.flags?.length || !n.editable;
    s += `<g class="gnode" data-id="${esc(n.id)}"><circle cx="${x}" cy="${y}" r="9" fill="${esc(n.hex)}" stroke="${flagged ? "var(--bad)" : "#1c2229"}" stroke-width="${flagged ? 2.5 : 1.2}"${flagged ? ' stroke-dasharray="3 2"' : ""}/>
      <text x="${x + (x >= cx ? 13 : -13)}" y="${y + 4}" text-anchor="${x >= cx ? "start" : "end"}" class="tick">${esc(n.id)}</text></g>`;
  }
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Extracted colour-role graph with ${nodes.length} roles">${s}</svg>`;
  host.querySelector("svg").addEventListener("pointermove", (ev) => {
    const gnode = ev.target.closest(".gnode");
    if (!gnode) return tooltip.hide();
    const n = byId[gnode.dataset.id];
    const deg = g.edges.filter((e) => e.left === n.id || e.right === n.id).length;
    const ctx = g.contexts.filter((c) => c.foreground === n.id || c.background === n.id).length;
    tooltip.show(`<strong>${esc(n.id)}</strong> · ${esc(n.kind)}${n.subtype ? ` (${esc(n.subtype)})` : ""}<br>${esc(n.property)} ${esc(n.hex)}${n.opacity != null && n.opacity < 1 ? ` α ${fmt(n.opacity, 2)}` : ""}<br>
      ${deg} relations · ${ctx} contrast contexts · ${n.occurrences} occurrences<br>${n.editable ? "editable" : "fixed"}${n.flags?.length ? ` · flags: ${esc(n.flags.join(", "))}` : ""}`, ev.clientX, ev.clientY);
  });
  host.querySelector("svg").addEventListener("pointerleave", () => tooltip.hide());
  return kinds;
}
