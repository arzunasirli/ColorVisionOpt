import { getJSON, esc, fmt, int, precomputed, notice, table, statusTag, tag, instanceLabel, source } from "../util.js";

const VERDICT = { CERTIFIED_COVERED: "certified covered", COUNTEREXAMPLE: "counterexample found" };

export default async function certificates(host) {
  const c = await getJSON("data/certificates.json");
  const d8 = c.darkly8;
  const complete = c.covers.filter((x) => !x.partial);
  const enc = complete.filter((x) => x.encoded === "CERTIFIED_COVERED").length;
  const raw = complete.filter((x) => x.raw === "CERTIFIED_COVERED").length;
  const nd = c.stored_sets.reduce((n, s) => n + s.proven_nondominated, 0) + d8.nondominated;
  const ndTotal = c.stored_sets.reduce((n, s) => n + s.points, 0) + d8.points;
  const coverRow = (x) => c.status_table.find((r) => r.instance === x.instance && r.tolerance === x.tolerance && r.set_type.startsWith("additive"));

  host.innerHTML = `
  <header class="page">
    <h1>Certificates ${precomputed("Precomputed certificates")}</h1>
    <p class="lede">Independent verification with ${esc(c.solver)}, a SAT-based solver that shares no code with the HiGHS MILP models.
      ${esc(c.rule)}</p>
  </header>
  <div class="stats">
    <div class="stat"><b>${int(c.small.checks)} / ${int(c.small.mismatches)}</b><span>checks / mismatches against exhaustive enumeration (${int(c.small.instances)} small instances)</span></div>
    <div class="stat"><b>${int(d8.points)}</b><span>vectors in the complete Darkly K = 8 Pareto set</span></div>
    <div class="stat"><b>${enc} / ${complete.length}</b><span>completed additive covers certified (encoded); ${raw} / ${complete.length} at exact ε</span></div>
    <div class="stat"><b>${int(nd)} / ${int(ndTotal)}</b><span>stored members proven nondominated (examined checkpoints)</span></div>
  </div>
  <p class="muted small">Exact-result run ${fmt(c.runs.exact_wall_s, 1)} s (peak ${int(c.runs.exact_rss_mb)} MB); coverage run ${fmt(c.runs.coverage_wall_s, 1)} s (peak ${int(c.runs.coverage_rss_mb)} MB), Apple M1, 8 GB.</p>

  <section class="block">
    <h2>Complete Pareto set: Darkly, K = 8</h2>
    ${table([{ label: "Certificate component", render: (r) => esc(r[0]) }, { label: "Result", render: (r) => r[1] }], [
      ["Stored vectors attainable (feasible witness)", `${int(d8.attained)} / ${int(d8.points)}`],
      ["Vectors proven nondominated (dominator search infeasible)", `${int(d8.nondominated)} / ${int(d8.points)}`],
      ["Completeness: search for any feasible vector not weakly dominated by the set", `${d8.completeness_status === "INFEASIBLE" ? tag("INFEASIBLE — complete", "good") : tag(d8.completeness_status, "warn")} in ${fmt(d8.completeness_s, 2)} s`],
      ["Negative control: remove one vector and search again", `${d8.negative_control.status === "CERTIFIED" ? tag("detected the removed vector", "good") : tag(d8.negative_control.status, "warn")} <span class="mono">(${d8.negative_control.found.map(int).join(", ")})</span>`],
      ["CP-SAT's own enumeration (60 s cap)", `${tag(`${d8.self_enumeration.status.toLowerCase()} — found ${d8.self_enumeration.found} of ${d8.points}`, "warn")}`],
    ])}
    <p class="small">The 666 vectors are exactly the encoded Pareto set, confirmed by two arguments: HiGHS box enumeration with a completeness theorem, and a single CP-SAT covering-infeasibility proof.
      CP-SAT's separate enumeration is incomplete and is not the basis of the claim.</p>
  </section>

  <section class="block">
    <h2>Additive ε-covers</h2>
    <p>Coverage and member nondominance are separate certificates. Coverage means every feasible vector lies within the tolerance of some representative;
      it does not prove that the representatives themselves are nondominated.</p>
    ${table([
      { label: "Instance", render: (x) => esc(instanceLabel(x.instance)) },
      { label: "Tolerance", render: (x) => esc(x.tolerance) },
      { label: "Representatives", num: true, render: (x) => int(x.representatives) },
      { label: "Pending boxes", num: true, render: (x) => int(x.pending_boxes) },
      { label: "Coverage, encoded", render: (x) => statusTag(VERDICT[x.encoded] ?? x.encoded) },
      { label: "Coverage, raw exact ε", render: (x) => statusTag(VERDICT[x.raw] ?? x.raw) },
      { label: "Member nondominance", render: (x) => esc(coverRow(x)?.independent_cpsat_member_nondominance ?? "—") },
      { label: "Checkpoint", render: (x) => `<code>${esc(x.source)}</code>` },
    ], c.covers)}
    ${notice("The Flatly and Lux K = 16 medium-tolerance covers are partial: CP-SAT finds counterexamples inside their stored pending boxes, so they are not certified. In the recovered K = 16 checkpoints, members added during recovery are HiGHS-certified and re-verified but were not checked for nondominance by CP-SAT.")}
    <h3>Negative controls</h3>
    <p class="small">The Darkly K = 8 coarse cover with each representative removed in turn: ${c.negative_controls.filter((n) => /COUNTER/.test(n.verdict)).length} of ${c.negative_controls.length} returned a verified counterexample.</p>
  </section>

  <section class="block">
    <h2>Member nondominance of stored checkpoints</h2>
    ${table([
      { label: "Instance", render: (x) => esc(instanceLabel(x.instance)) },
      { label: "Checkpoint", render: (x) => esc(x.source) },
      { label: "Members", num: true, render: (x) => int(x.points) },
      { label: "Proven nondominated", num: true, render: (x) => int(x.proven_nondominated) },
      { label: "Dominated", num: true, render: (x) => int(x.dominated) },
    ], [{ instance: "darkly-8", source: "complete exact Pareto set", points: d8.points, proven_nondominated: d8.nondominated, dominated: 0 }, ...c.stored_sets])}
    <p class="muted small">Soundness is not completeness: the Flatly and Lux K = 8 exact-enumeration sets remain partial.</p>
  </section>

  <section class="block">
    <h2>Certification status of every set</h2>
    ${table([
      { label: "Instance", render: (x) => esc(instanceLabel(x.instance)) },
      { label: "Set", render: (x) => esc(x.set_type) },
      { label: "Tol.", render: (x) => esc(x.tolerance) },
      { label: "Status", render: (x) => statusTag(x.status) },
      { label: "Size", num: true, render: (x) => esc(x.size) },
      { label: "Primary certification", render: (x) => esc(x.primary_certification) },
      { label: "Independent coverage / completeness", render: (x) => esc(x.independent_cpsat_coverage_or_completeness) },
      { label: "Member nondominance", render: (x) => esc(x.independent_cpsat_member_nondominance) },
    ], c.status_table, "scroll")}
    ${source("paper/evidence/tables/certification_status.csv; math13/results/math13_results.json; math13b/results/coverage_results.json")}
  </section>

  <section class="block">
    <h2>Limitations</h2>
    <ul>
      <li>All certificates concern the encoded objectives on fixed candidate domains: simulated CVD separation and a historical modeled power function. They are not physical, perceptual or universal optimality claims.</li>
      <li>Scope: this page shows the stored accepted-phase certificates (Phases 1–5), in which only Darkly, K = 8 has a complete exact Pareto set. Later research phases extended them: flatly-8 (1,680 vectors), lux-8 (1,050) and darkly-16 (3,990) are complete encoded Pareto fronts, flatly-16 (5,303) and lux-16 (3,173) are certified partial fronts, and all 18 ε-covers are complete and coverage-certified. Those larger sets are not loaded here; the final table is the repository file paper/evidence/tables/final_results.csv (not served by the Studio). Completeness is in encoded objectives, and a certified partial front is a lower bound, not a complete front.</li>
      <li>Exhaustive cross-checks are limited to instances with at most ${int(c.small.max_assignments)} assignments.</li>
      <li>The CP-SAT model shares its input parser and one of its two evaluators with the enumeration oracle.</li>
    </ul>
  </section>`;
}
