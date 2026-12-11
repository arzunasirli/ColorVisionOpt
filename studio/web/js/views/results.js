import { getJSON, esc, fmt, int, pct, precomputed, notice, table, source, instanceLabel, SEL_LABEL } from "../util.js";
import { lineChart, dotPlot, legendHTML, SERIES } from "../plot.js";

const METHOD = { local_search: "Restart local search", random_search: "Uniform random search", greedy: "Greedy construction" };
const FORM = { pairwise: "Pairwise threshold MILP", aggregated: "Aggregated threshold MILP", marginal: "Marginal MILP" };
const PRACT = { original: "Original", dark: "Dark conversion", okabe_ito: "Okabe–Ito mapping", greedy: "Greedy repair", balanced_k8: "Certified balanced (K = 8)" };
const IFACE = { flatly: "Flatly dashboard", darkly: "Darkly dashboard", lux: "Lux dashboard", shop: "Shop Homepage", admin: "SB Admin" };
const EVO = { nsga2: "NSGA-II", random: "Uniform random", local: "Restart local search" };
const SCEN = { normal: "Normal", protanopia: "Machado protan", deuteranopia: "Machado deutan", tritanopia: "Brettel tritan" };
const SHAPES = ["circle", "diamond", "triangle", "square", "circle"];

export default async function results(host) {
  const r = await getJSON("data/results.json");
  const h = r.heuristics;

  host.innerHTML = `
  <header class="page">
    <h1>Research results ${precomputed()}</h1>
    <p class="lede">Accepted benchmark, baseline, sensitivity and external-evidence results. Separation is in raw ΔE00; power is modeled
      (historical HTC Nexus One PowerTutor model), never measured.</p>
  </header>

  <section class="block" id="heuristics">
    <h2>Exact MILP versus heuristics on identical subproblems</h2>
    <p>Each of ${int(h.exact.subproblems)} certified lexicographic ε-constraint subproblems was solved exactly and by three heuristics with 10,000 full-assignment
      evaluations (10 seeds for the stochastic methods). The exact MILP certified every optimum in ${fmt(h.exact.mean_runtime_s, 3)} s on average.</p>
    ${table([
      { label: "Method", render: (m) => esc(METHOD[m.method] ?? m.method) },
      { label: "Runs", num: true, render: (m) => int(m.runs) },
      { label: "Feasible runs", num: true, render: (m) => `${fmt(m.feasible_pct, 1)}%` },
      { label: "Runs at certified optimum", num: true, render: (m) => `${fmt(m.optimal_pct_runs, 1)}%` },
      { label: "Subproblems solved by best of 10 seeds", num: true, render: (m) => (m.optimal_best_of_seeds == null ? "—" : `${int(m.optimal_best_of_seeds)} / ${int(m.subproblems)}`) },
      { label: "Median separation gap (ΔE00)", num: true, render: (m) => fmt(m.median_gap_dE00, 2) },
      { label: "Maximum gap (ΔE00)", num: true, render: (m) => fmt(m.max_gap_dE00, 2) },
      { label: "Mean runtime (s)", num: true, render: (m) => fmt(m.mean_runtime_s, 4) },
    ], h.methods)}
    <p class="small">Heuristics can match an optimum but cannot certify it, and cannot prove infeasibility: across ${int(h.infeasible_runs)} runs on proven-infeasible
      subproblems none claimed a feasible palette. Greedy construction is deterministic (one run per subproblem). Gaps are over feasible runs only.</p>
    ${source(h.source)}
  </section>

  <section class="block" id="scalability">
    <h2>Formulation scalability</h2>
    <p>Median MILP solve time for minimum-fidelity subproblems with separation and power budgets, at K = 8 to 64 candidates per role
      (up to about 10<sup>19.8</sup> assignments). Logarithmic vertical axis.</p>
    <div class="plot" id="scal-plot"></div>
    ${legendHTML(Object.keys(FORM).map((f, i) => ({ label: FORM[f], color: SERIES[i], shape: SHAPES[i] })))}
    ${table([
      { label: "K", num: true, render: (x) => int(x.k) },
      { label: "Formulation", render: (x) => esc(FORM[x.formulation]) },
      { label: "log<sub>10</sub> assignments", num: true, render: (x) => fmt(x.log10_space, 2) },
      { label: "Certified", num: true, render: (x) => `${x.certified} / ${x.runs}` },
      { label: "Median (s)", num: true, render: (x) => fmt(x.median_milp_s, 3) },
      { label: "Maximum (s)", num: true, render: (x) => fmt(x.max_milp_s, 2) },
    ], r.scalability.rows, "scroll")}
    ${notice("Negative result: the aggregated formulation tightens the LP relaxation but is not faster than the pairwise formulation at K ≥ 32.")}
    ${source(r.scalability.source)}
  </section>

  <section class="block" id="evolutionary">
    <h2>Matched-budget multiobjective search</h2>
    <p>Median normalized hypervolume (higher is better) and IGD+ (lower is better) after 10,000 evaluations, 10 seeds. These searches carry no optimality certificate.</p>
    ${table([
      { label: "Instance", render: (i) => esc(instanceLabel(i)) },
      ...Object.entries(EVO).flatMap(([k, l]) => [
        { label: `${esc(l)} HV`, num: true, render: (i) => fmt(r.evolutionary.rows[i]?.[k]?.hypervolume, 3) },
        { label: `${esc(l)} IGD+`, num: true, render: (i) => fmt(r.evolutionary.rows[i]?.[k]?.igd_plus, 4) },
      ]),
    ], Object.keys(r.evolutionary.rows).sort())}
    <p class="muted small">${esc(r.evolutionary.note)} IGD+ references are pooled empirical sets except for Darkly K = 8, which uses the complete Pareto set.</p>
    ${source(r.evolutionary.source)}
  </section>

  <section class="block" id="practical">
    <h2>Practical recoloring baselines</h2>
    <p>Worst-case simulated separation of rendered pages for three practical recipes and the certified balanced palette (K = 8). Practical recipes operate on unrestricted RGB.</p>
    <div class="plot" id="prac-plot"></div>
    ${legendHTML(Object.keys(PRACT).map((m, i) => ({ label: PRACT[m], color: SERIES[i], shape: SHAPES[i] })))}
    ${table([
      { label: "Interface", render: (x) => esc(IFACE[x.interface]) },
      { label: "Method", render: (x) => esc(PRACT[x.method]) },
      { label: "Separation (ΔE00)", num: true, render: (x) => fmt(x.separation_dE00, 2) },
      { label: "Fidelity deviation (ΔE00)", num: true, render: (x) => fmt(x.fidelity_dE00, 2) },
      { label: "Full-render power change", num: true, render: (x) => pct(x.power_change_pct, 2) },
      { label: "Contrast failures", num: true, render: (x) => int(x.wcag_failures) },
      { label: "Critical failures", num: true, render: (x) => int(x.critical_failures) },
    ], r.practical.rows, "scroll")}
    ${notice("Mixed result: the certified palette has the highest worst-case separation on every layout, but greedy repair deviates less from the original everywhere and dark conversion uses less modeled power on four of five layouts.")}
    ${source(r.practical.source)}
  </section>

  <section class="block" id="sensitivity">
    <h2>Model sensitivity</h2>
    <h3>Cost of ignoring color-vision deficiency</h3>
    <p>Worst-case simulated separation of the normal-vision-only optimum and the CVD-aware optimum under matched fidelity and power budgets, scored under the CVD-aware objective.</p>
    <div class="plot" id="price-plot"></div>
    ${legendHTML([{ label: "Normal-vision-only optimum", color: SERIES[1], shape: "diamond" }, { label: "CVD-aware optimum", color: SERIES[0], shape: "circle" }])}
    <p class="small">At minimum-deviation budgets both optima coincide (loss 0), so they are omitted from the plot.</p>
    <h3>Regret under other simulation models</h3>
    ${table([
      { label: "Simulation variant", render: (x) => esc({ BRETTEL: "Brettel dichromacy", M80: "Machado severity 80", M50: "Machado severity 50" }[x.variant] ?? x.variant) },
      { label: "Palette", render: (x) => esc(SEL_LABEL[x.palette] ?? x.palette) },
      { label: "Maximum regret (ΔE00)", num: true, render: (x) => fmt(x.max_regret_dE00, 2) },
      { label: "Maximum relative regret", num: true, render: (x) => `${fmt(x.max_relative_pct, 1)}%` },
    ], r.regret.rows)}
    <p class="muted small">Robustness to modeling assumptions only; not clinical validation. Large relative values for minimum modeled power come from one instance (Lux, K = 16) with small separation.</p>
    ${source(`${r.price_of_ignoring_cvd.source}; ${r.regret.source}`)}
  </section>

  <section class="block" id="external">
    <h2>External empirical evidence</h2>
    <p>Third-party data used to check modeling choices. They do not evaluate the optimized palettes.</p>
    <h3>Human dissimilarity ratings (rank agreement)</h3>
    ${table([
      { label: "Cohort", render: (x) => esc(x.cohort === "typical" ? "Color-typical" : "Screened color-atypical") + (x.analysis === "include_anomaly" ? " <span class='muted'>(sensitivity)</span>" : "") },
      { label: "Predictor", render: (x) => esc(SCEN[x.scenario]) },
      { label: "Participants", num: true, render: (x) => int(x.participants) },
      { label: "Median ρ [95% CI]", num: true, render: (x) => `${fmt(x.median_rho, 3)} [${fmt(x.rho_ci_low, 3)}, ${fmt(x.rho_ci_high, 3)}]` },
      { label: "Median Δρ vs normal [95% CI]", num: true, render: (x) => (x.scenario === "normal" ? "reference" : `${fmt(x.median_paired_delta, 3)} [${fmt(x.delta_ci_low, 3)}, ${fmt(x.delta_ci_high, 3)}]`) },
    ], r.human.rows)}
    <h3>Measured display-rail power, Google Pixel 8 (ranking agreement)</h3>
    ${table([
      { label: "Analysis", render: (x) => esc(x.analysis === "primary_1_to_100" ? "Brightness levels 1–100" : "Including level 0") },
      { label: "Scenarios", num: true, render: (x) => int(x.scenarios) },
      { label: "Predictor", render: (x) => esc({ brightness_only: "Brightness alone", content_only: "PowerTutor content term alone", brightness_times_content: "Brightness × content term" }[x.predictor]) },
      { label: "Spearman ρ [95% CI]", num: true, render: (x) => `${fmt(x.rho, 3)} [${fmt(x.ci_low, 3)}, ${fmt(x.ci_high, 3)}]` },
    ], r.oled_external.rows)}
    ${notice("These are rank correlations on one modern device's measured rail readings. They do not validate absolute power, per-pixel power or energy savings, and nothing was measured on the optimized palettes. Pooled, the content term alone ranks worse than brightness alone.")}
    ${source(`${r.human.source}; ${r.oled_external.source}`)}
  </section>

  <section class="block" id="negative">
    <h2>Negative and limiting findings</h2>
    ${table([
      { key: "area", label: "Area" }, { key: "finding", label: "Finding" }, { key: "measurement", label: "Measurement" },
      { label: "Claim", render: (x) => `<span class="mono">${esc(x.claim)}</span>` },
    ], r.negative.rows)}
    ${source(r.negative.source)}
  </section>`;

  // scalability line chart
  const forms = Object.keys(FORM);
  lineChart(host.querySelector("#scal-plot"), forms.map((f, i) => ({
    label: FORM[f].replace(" MILP", ""), color: SERIES[i], shape: SHAPES[i],
    points: r.scalability.rows.filter((x) => x.formulation === f).map((x) => ({ x: x.k, y: Math.max(x.median_milp_s, 1e-3), tip: `<strong>${esc(FORM[f])}</strong>, K = ${x.k}<br>Median ${fmt(x.median_milp_s, 3)} s · certified ${x.certified}/${x.runs}` })),
  })), { xLabel: "Candidates per role (K)", yLabel: "Median MILP time (s)", logY: true });

  // practical baselines dot plot
  const ifaces = Object.keys(IFACE);
  dotPlot(host.querySelector("#prac-plot"), ifaces.map((k) => ({ key: k, label: IFACE[k] })),
    Object.keys(PRACT).map((m, i) => ({
      label: PRACT[m], color: SERIES[i], shape: SHAPES[i],
      values: Object.fromEntries(r.practical.rows.filter((x) => x.method === m).map((x) => [x.interface, {
        v: x.separation_dE00,
        tip: `<strong>${esc(PRACT[m])}</strong>, ${esc(IFACE[x.interface])}<br>Separation ${fmt(x.separation_dE00, 2)} ΔE00<br>Fidelity ${fmt(x.fidelity_dE00, 2)} ΔE00<br>Power ${pct(x.power_change_pct, 1)} (modeled)`,
      }])),
    })), { xLabel: "Worst-case simulated separation (raw ΔE00)", x0: 0 });

  // price of ignoring CVD
  const pr = r.price_of_ignoring_cvd.rows.filter((x) => x.budget !== "minimum_deviation");
  const rows = pr.map((x) => ({ key: `${x.instance}|${x.budget}`, label: `${instanceLabel(x.instance)}, ${x.budget === "balanced" ? "bal." : "max."}` }));
  const mkv = (field, name) => Object.fromEntries(pr.map((x) => [`${x.instance}|${x.budget}`, {
    v: x[field], tip: `<strong>${name}</strong><br>${esc(instanceLabel(x.instance))}, ${esc(SEL_LABEL[x.budget])} budgets<br>${fmt(x[field], 2)} ΔE00 · loss ${fmt(x.loss_dE00, 2)} ΔE00`,
  }]));
  dotPlot(host.querySelector("#price-plot"), rows, [
    { label: "Normal-vision-only", color: SERIES[1], shape: "diamond", values: mkv("normal_only_dE00", "Normal-vision-only optimum") },
    { label: "CVD-aware", color: SERIES[0], shape: "circle", values: mkv("cvd_aware_dE00", "CVD-aware optimum") },
  ], { xLabel: "Worst-case simulated separation (raw ΔE00)", x0: 0 });
}
