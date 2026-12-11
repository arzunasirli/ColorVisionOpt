// Semantic review, bound approvals and verified export for a finished optimization job.
// Every action creates a new engine job bound to this one; nothing is approved unless the user selects it.
import { esc, fmt, int, notice, errorBox, table, tag, sw } from "../util.js";
import { api, OUTCOME } from "../live.js";
import { go } from "../app.js";

export const CAT = {
  P1_STATE_BELOW_FLOOR: ["State pair below the floor", "Accepting makes the pair a hard separation relation."],
  P2_STATE_VARIANT: ["State variant within a component", "Accepting makes the variants a hard separation relation."],
  P3_MIXED_PAINT_SELECTION: ["Mixed-paint selection", "Accepting records an acknowledgement only; it cannot be enforced."],
  P4_UNLABELLED_REPEAT: ["Repeated component without state evidence", "No state words were found; rejecting removes the item from the queue."],
  P5_UNMEASURABLE: ["Unmeasurable (translucent paint)", "The paints cannot be measured, so an acceptance cannot be enforced."],
};
const DEC = [["", "No decision"], ["accept", "Accept"], ["reject", "Reject"], ["defer", "Defer"]];
const sel = (level, key, value) => `<select data-level="${level}" data-key="${esc(key)}" aria-label="Decision for ${esc(level)} ${esc(key)}">${DEC.map(([v, l]) => `<option value="${v}"${v === (value || "") ? " selected" : ""}>${l}</option>`).join("")}</select>`;
const short = (p) => String(p).replace(/body > /, "").replace(/:nth-child/g, "·");

export function reviewHTML(job, s) {
  const paint = (hex, alpha) => (typeof hex === "string" && /^#[0-9a-f]{6}$/i.test(hex) ? `${sw(hex)}<small>${esc(hex)}${alpha != null && alpha < 1 ? ` · α ${fmt(alpha, 2)}` : ""}</small>` : '<small class="muted">not recorded</small>');
  const roleChip = (id) => {
    const r = s.original_roles?.[id], v = s.palette?.[id];
    if (!r) return `<div class="role-preview"><strong>Unmapped component</strong><span class="muted small">No colour record for this role.</span><details><summary>Role identifier</summary><span class="mono">${esc(id)}</span></details></div>`;
    return `<div class="role-preview"><strong>${esc(`${r.kind ?? "component"} · ${r.property || "paint"}`)}</strong><div class="paint-pair"><span>${paint(r.hex, r.opacity)}<small>Original</small></span><span aria-hidden="true">→</span><span>${v ? paint(v.hex, v.alpha) : '<small class="muted">no optimized colour</small>'}<small>Optimized</small></span></div><code>${esc(r.selector || "selector not recorded")}</code><details><summary>Role identifier</summary><span class="mono">${esc(id)}</span></details></div>`;
  };
  const rev = s.review ?? {}, groups = rev.groups ?? [], applied = rev.decisions_applied ?? {}, pending = new Set(rev.pending_ids ?? []);
  const prm = job.params.review ?? { decisions: {}, group_decisions: {}, category_decisions: {} };
  const queue = Object.fromEntries((s.semantic.review_queue ?? []).map((q) => [q.review_id, q]));
  const status = {};
  for (const [k, l] of [["accepted", "accepted"], ["accepted_unenforced", "accepted, not enforceable"], ["rejected", "rejected"]]) for (const id of applied[k] ?? []) status[id] = l;
  const deferred = rev.deferred_ids ?? [];
  for (const id of deferred) status[id] = "deferred";
  const st = (g) => {
    const set = [...new Set(g.member_ids.map((i) => status[i] ?? (pending.has(i) ? "pending" : "decided")))];
    return set.length === 1 ? set[0] : "mixed";
  };
  const statusTag = (x) => tag(x, x === "pending" ? "warn" : x.startsWith("accepted") || x === "rejected" ? "good" : x === "deferred" ? "warn" : "");
  const cats = Object.entries(rev.by_category ?? {}).filter(([, n]) => n > 0);
  const binding = s.approval_binding ?? {}, ss = s.studio_binding;
  const dec = applied;
  const enforce = (g) => (g.proposed_constraint.enforceable
    ? `<span class="tag good">Hard relation</span> floor ${fmt(g.proposed_constraint.floor, 1)} ΔE00`
    : `<span class="tag warn">Acknowledgement only</span> not enforceable`);
  return `
  <h2 id="review">Review color relationships</h2>
  <div class="review-intro"><strong>${pending.size} decisions pending</strong><p>Decide which color relationships need to remain distinct. Inspect the affected components before choosing.</p></div>
  ${job.params.parent ? `<p class="small">Derived from job <a class="mono" href="#/optimization?job=${esc(job.params.parent)}&step=results">${esc(job.params.parent)}</a>${(job.params.review_inherited ?? []).length ? `; decisions inherited unchanged: ${esc(job.params.review_inherited.join(", "))}` : ""}.</p>` : ""}
  <p>These are pairs of components that look like different states (for example a success and a danger card) but that the detector could not confirm on its own.
    Your decision tells the optimizer whether each pair matters.</p>
  <dl class="defs small">
    <dt>Accept</dt><dd>This pair must stay distinguishable. If the pair can be enforced, the optimizer adds it as a hard rule and re-solves.</dd>
    <dt>Reject</dt><dd>This is not a meaningful state pair. It is dropped and adds no rule.</dd>
    <dt>Defer</dt><dd>Decide later. The item stays unresolved and blocks readiness.</dd>
  </dl>
  <p class="muted small">A decision on a single item overrides its group, which overrides its category; any disagreement is reported. Nothing is decided for you.</p>
  ${(() => {
    const total = Object.values(queue).length || groups.reduce((n, g) => n + g.size, 0), left = pending.size;
    return total ? `<div class="banner ${left ? "warn" : "good"}" id="review-left"><strong>${left ? `${left} of ${total} review item${total === 1 ? "" : "s"} still need${left === 1 ? "s" : ""} a decision.` : `All ${total} review items are decided.`}</strong>
      ${left ? '<button type="button" class="plain" id="show-unresolved">Show unresolved</button>' : `<a class="primary-link blue" href="#/optimization?job=${esc(job.id)}&step=results">Continue to verification →</a>`}</div>` : "";
  })()}
  ${groups.length ? `
  <h3>Bulk decisions by category</h3>
  ${table([
    { label: "Category", render: ([c]) => `${esc(CAT[c]?.[0] ?? c)}<br><span class="muted small">${esc(CAT[c]?.[1] ?? "")}</span>` },
    { label: "Items", num: true, render: ([, n]) => int(n) },
    { label: "Groups", num: true, render: ([c]) => int(rev.groups_by_category?.[c] ?? groups.filter((g) => g.category === c).length) },
    { label: "Decision for all", render: ([c]) => sel("category", c, prm.category_decisions?.[c]) },
  ], cats)}
  <h3>Review individual relationships</h3>
  <div class="filters" role="group" aria-label="Filter review groups">
    <label>Category <select id="f-cat"><option value="">All</option>${cats.map(([c]) => `<option value="${esc(c)}">${esc(CAT[c]?.[0] ?? c)}</option>`).join("")}</select></label>
    <label>Status <select id="f-status"><option value="">All</option><option value="pending">Pending</option><option value="decided">Accepted or rejected</option><option value="deferred">Deferred</option></select></label>
    <label class="check"><input type="checkbox" id="f-enf"> Enforceable only</label>
    <label>Search <input type="search" id="f-q" placeholder="role, evidence or id"></label>
    <span id="f-count" class="muted small" aria-live="polite"></span>
  </div>
  <div class="rv-list">${groups.map((g) => {
    const orig = g.original_robust_de00, roles = g.roles ?? [];
    return `<div class="rv" data-gid="${esc(g.group_id)}" data-cat="${esc(g.category)}" data-status="${esc(st(g))}" data-enf="${g.proposed_constraint.enforceable ? 1 : 0}" data-q="${esc([g.group_id, ...roles, ...(g.evidence ?? []), ...g.member_ids].join(" ").toLowerCase())}">
      <div class="rv-main">
        <div class="rv-head"><strong>${esc(CAT[g.category]?.[0] ?? g.category)}</strong> ${statusTag(st(g))}
          <span class="muted small">${orig ? `original separation ${orig.min === orig.max ? fmt(orig.min, 1) : `${fmt(orig.min, 1)}–${fmt(orig.max, 1)}`} ΔE00` : "original separation not measured"}</span></div>
        <div class="rv-roles role-previews">${roles.length ? roles.map(roleChip).join("") : '<span class="muted small">Not mapped to colour roles: no swatches or selectors are available for this item.</span>'}</div>
        <div class="small">${(g.evidence ?? []).length ? `Evidence: ${(g.evidence ?? []).map((e) => `<code>${esc(e)}</code>`).join(" ")}` : '<span class="muted">No state evidence recorded.</span>'}
          · ${enforce(g)}</div>
        <details class="technical"><summary>Items and technical details (${int(g.size)})</summary>
          <p class="small">Group <span class="mono">${esc(g.group_id)}</span> · ${esc(g.proposed_constraint.type)}</p>
          ${g.member_ids.map((id) => {
            const q = queue[id];
            return `<div class="member"><span class="mono">${esc(id)}</span> ${statusTag(status[id] ?? (pending.has(id) ? "pending" : "decided"))}
              <span class="small">${q ? q.members.map((m) => `<code>${esc(short(m))}</code>`).join(" vs ") : '<span class="muted">element paths not recorded</span>'}</span>
              <label class="small">Override for this item ${sel("id", id, prm.decisions?.[id])}</label></div>`;
          }).join("")}</details>
      </div>
      <label class="rv-decide small">Group decision ${sel("group", g.group_id, prm.group_decisions?.[g.group_id])}</label>
    </div>`;
  }).join("")}</div>
  <div class="actions"><button type="button" class="primary" id="reoptimize">Re-optimize with these decisions</button>
    <span class="muted small">Runs a new engine job. Accepted enforceable items become constraints; the result may change or become infeasible.</span></div>
  <div id="review-msg"></div>` : notice("This result has no review items.")}

  <h3>Decision summary</h3>
  ${table([
    { label: "Decision", render: (r) => esc(r[0]) }, { label: "Items", num: true, render: (r) => int(r[1].length) }, { label: "Meaning", render: (r) => esc(r[2]) },
  ], [
    ["Accepted and enforced", dec.accepted ?? [], "Compiled as hard relations in the optimization."],
    ["Accepted, not enforceable", dec.accepted_unenforced ?? [], "Recorded as an acknowledgement; no constraint was added."],
    ["Rejected", dec.rejected ?? [], "Removed from the review queue."],
    ["Deferred", deferred, "Kept pending on purpose; blocks readiness."],
    ["Unknown identifiers", dec.unknown_ids ?? [], "Not in the current queue; reported as stale."],
    ["Pending (no decision or deferred)", [...pending], "Blocks readiness until accepted or rejected."],
  ])}
  ${(binding.conflicts ?? []).length ? `<h3>Decision conflicts (precedence applied)</h3>${table([
    { label: "Item", render: (c) => `<span class="mono">${esc(c.review_id)}</span>` }, { label: "Winning level", render: (c) => esc(c.winner) },
    { label: "Values", render: (c) => esc(JSON.stringify(c.values)) }], binding.conflicts)}` : '<p class="small muted">No decision conflicts.</p>'}
  ${(binding.stale ?? []).length || (binding.invalid ?? []).length ? notice(`<strong>Approvals rejected by the engine.</strong> ${(binding.stale ?? []).map((x) => `stale (${esc(x.kind)}): ${esc(x.reason)}`).join("; ")} ${(binding.invalid ?? []).map((x) => `invalid ${esc(x.source)} ${esc(x.key)} = ${esc(x.value)}`).join("; ")}`, "error") : ""}
  ${ss && !ss.config_match ? notice("<strong>Configuration changed.</strong> These approvals were made under a different configuration than the one used here, so they cannot make this result application-ready.", "error") : ""}`;
}

export function approvalsHTML(job, s) {
  const ch = s.design_property_changes ?? [], fp = s.fingerprints ?? {}, un = s.unsupported_contexts ?? [];
  const rd = s.readiness ?? {}, pendingDesign = new Set(rd.pending_design_approvals ?? []);
  const nUn = un.reduce((n, u) => n + (u.count ?? 1), 0);
  return `
  <h2 id="approvals">Design approvals and acknowledgements</h2>
  <p>Approvals apply to <strong>this</strong> result only. Changing a decision or the configuration produces a different result that needs new approvals, and stale approvals are rejected.
    Review decisions are carried over unchanged.</p>
  <details class="technical"><summary>Technical details: what the approvals are bound to</summary><p class="small">Source <span class="mono">${esc((fp.source_sha256 ?? "").slice(0, 12))}</span>,
    result <span class="mono">${esc(fp.result ?? "—")}</span>, configuration <span class="mono">${esc((job.params.config_sha256 ?? "").slice(0, 12))}</span>, ${int((s.review?.groups ?? []).length)} review groups.</p></details>
  <h3>Design changes</h3>
  ${ch.length ? table([
    { label: "Approve", render: (c) => `<input type="checkbox" data-design="${esc(c.role)}" aria-label="Approve change to ${esc(c.role)}"${!pendingDesign.has(c.role) ? " checked" : ""}>` },
    { label: "Role", render: (c) => `<span class="mono">${esc(c.role)}</span>` },
    { label: "Change", render: (c) => esc(c.property) },
    { label: "Original", num: true, render: (c) => fmt(c.original_alpha, 2) }, { label: "Selected", num: true, render: (c) => fmt(c.selected_alpha, 2) },
    { label: "Status", render: (c) => (pendingDesign.has(c.role) ? tag("pending", "warn") : tag("approved", "good")) },
  ], ch) + `<p class="muted small">Opacity changes alter the design, not only colours; each must be approved individually.</p>` : notice("This result makes no opacity or other design-property changes.")}
  <h3>Unsupported contexts</h3>
  ${un.length ? `<p class="small">${int(nUn)} contexts could not be validated and keep their original colours (see the list below).</p>
    <label class="check"><input type="checkbox" id="ack"${rd.unsupported_acknowledged ? " checked" : ""}> I have reviewed these unsupported contexts and acknowledge that they are not validated for this result.</label>`
    : notice("This result has no unsupported contexts.")}
  <div class="actions"><button type="button" class="primary" id="approve">Submit approvals and verify</button>
    <span class="muted small">Runs a new engine job bound to this result, then the independent fresh-page verification. Nothing is pre-selected.</span></div>
  <div id="approve-msg"></div>`;
}

export function exportHTML(job, s) {
  const app = s.application ?? { ready: false, blocking_reasons: [] };
  return `
  <h2 id="export">Export</h2>
  ${app.ready ? `<div class="notice ok"><strong>Application-ready.</strong> The engine confirms <span class="mono">ready_to_apply</span> for this result, bound approvals are valid and the independent fresh-page
      verification passed. The server re-checks this before every download.</div>
    <p><a class="primary-link" id="dl-css" href="api/jobs/${esc(job.id)}/export/css" download>Download verified CSS</a>
      <span class="muted small mono">${int(app.css_bytes)} bytes · sha256 ${esc((app.css_sha256 ?? "").slice(0, 16))}…</span></p>`
  : `<div class="notice error"><strong>Not application-ready.</strong> CSS export is disabled and the server refuses it.</div>
    <ul>${app.blocking_reasons.map((r) => `<li>${esc(r.replace(/^solver\/loop status (\w+)$/, (_, c) => `Solver outcome: ${OUTCOME[c]?.[0] ?? c}`))}</li>`).join("")}</ul>
    <p><button type="button" class="primary" id="dl-css" disabled>Download verified CSS</button></p>`}
  <p><a class="plain-link" id="dl-report" href="api/jobs/${esc(job.id)}/export/report" download>Download diagnostic report (JSON)</a>
    <span class="muted small">${app.ready ? "Includes objectives, configuration, solver status, verification scope and limitations." : "Labelled as not application-ready; includes objectives, configuration, solver status, verification scope and limitations."}</span></p>`;
}

export function bindReview(box, job, s) {
  const collect = () => {
    const out = { decisions: {}, group_decisions: {}, category_decisions: {} };
    box.querySelectorAll("select[data-level]").forEach((el) => {
      if (el.value) out[{ id: "decisions", group: "group_decisions", category: "category_decisions" }[el.dataset.level]][el.dataset.key] = el.value;
    });
    return out;
  };
  const submit = async (review, msgSel, step) => {
    const msg = box.querySelector(msgSel);
    try {
      const { id } = await api("api/jobs", { mode: "optimize", parent: job.id, review });
      go("optimization", { job: id, step });
    } catch (e) {
      if (msg?.isConnected) msg.innerHTML = errorBox(`${e.outcome ? `${e.outcome}: ` : ""}${e.message}`);
    }
  };
  box.querySelector("#reoptimize")?.addEventListener("click", () => submit(collect(), "#review-msg", "results"));
  box.querySelector("#approve")?.addEventListener("click", () => submit({
    approve_design: [...box.querySelectorAll("input[data-design]:checked")].map((c) => c.dataset.design),
    acknowledge_unsupported: !!box.querySelector("#ack:checked"),
  }, "#approve-msg", "results"));

  // review-group filters (client side; decisions in hidden rows are kept and still submitted)
  box.querySelector("#show-unresolved")?.addEventListener("click", () => {
    const f = box.querySelector("#f-status");
    if (f) { f.value = "pending"; f.dispatchEvent(new Event("input")); box.querySelector(".rv-list")?.scrollIntoView?.({ block: "start" }); }
  });
  const rows = [...box.querySelectorAll(".rv[data-cat]")];
  const apply = () => {
    const cat = box.querySelector("#f-cat")?.value, st = box.querySelector("#f-status")?.value, enf = box.querySelector("#f-enf")?.checked, q = (box.querySelector("#f-q")?.value ?? "").trim().toLowerCase();
    let shown = 0;
    for (const r of rows) {
      const status = r.dataset.status, decided = status.startsWith("accepted") || status === "rejected";
      const ok = (!cat || r.dataset.cat === cat) && (!st || (st === "decided" ? decided : status === st)) && (!enf || r.dataset.enf === "1") && (!q || r.dataset.q.includes(q));
      r.hidden = !ok;
      shown += ok;
    }
    const c = box.querySelector("#f-count");
    if (c) c.textContent = `Showing ${shown} of ${rows.length} groups`;
  };
  box.querySelectorAll("#f-cat, #f-status, #f-enf, #f-q").forEach((el) => el.addEventListener("input", apply));
  apply();
}
