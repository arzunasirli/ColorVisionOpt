// Secondary research-evidence area: key findings (ledger), research results and certificates. All underlying data is kept.
import { getJSON, esc, precomputed } from "../util.js";
import results from "./results.js";
import certificates from "./certificates.js";

const TABS = [["findings", "Key findings"], ["results", "Results and negative findings"], ["certificates", "Certificates"]];

export default async function evidence(host, params, ctx) {
  const tab = TABS.some(([t]) => t === params.get("tab")) ? params.get("tab") : "findings";
  host.innerHTML = `
  <header class="page">
    <h1>Research evidence ${precomputed()}</h1>
    <p class="lede">Stored, accepted results behind the application: findings, benchmark tables, sensitivity and external evidence, negative results and independent certificates.</p>
    <div class="tabs" role="tablist">${TABS.map(([t, l]) => `<a role="tab" href="#/evidence?tab=${t}" aria-selected="${t === tab}">${l}</a>`).join("")}</div>
  </header><div id="tab"></div>`;
  const body = host.querySelector("#tab");
  if (tab === "findings") {
    const d = await getJSON("data/overview.json");
    if (!ctx.isCurrent()) return;
    body.innerHTML = `<ol class="findings">${d.claims.map((c) => `<li><span class="cid">${esc(c.claim_id)}</span><div>
      <div>${esc(c.academic_claim)}</div><div class="res">${esc(c.exact_numerical_result)} <span class="muted small">(${esc(c.unit)})</span></div>
      <div class="small">Status: ${esc(c.certification_status)}</div><div class="lim">Limitation: ${esc(c.scientific_limitation)}</div></div></li>`).join("")}</ol>
      <p class="muted small">Claim identifiers refer to <code>paper/evidence/CLAIM_LEDGER.csv</code>, which lists each value's source artifact, field and reproduction command.</p>`;
    return;
  }
  await (tab === "results" ? results : certificates)(body, params, ctx);
}
