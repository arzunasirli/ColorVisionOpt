import { getJSON, esc, precomputed, table } from "../util.js";

export default async function overview(host) {
  const d = await getJSON("data/overview.json");
  const objectives = [
    { o: "Robust perceptual separation", dir: "Maximize", def: "Minimum CIEDE2000 distance over designated role pairs under normal vision and simulated protan, deutan (Machado, severity 100) and tritan (Brettel) vision", unit: "raw ΔE00" },
    { o: "Palette fidelity", dir: "Minimize", def: "Equal-weight mean CIEDE2000 distance between each role's assigned and original color (11 roles)", unit: "weighted ΔE00" },
    { o: "Modeled OLED content power", dir: "Minimize", def: "Area-weighted per-pixel power of the historical HTC Nexus One PowerTutor model at brightness 255 — a model estimate, not a measurement", unit: "µW/pixel" },
  ];
  host.innerHTML = `
  <header class="page">
    <h1>Certified palette optimization for robustness to color-vision deficiency</h1>
    <p class="lede">An interface's semantic color roles are recolored by choosing one candidate color per role, trading off simulated
      color-deficient separation, fidelity to the original design and modeled display power under hard contrast constraints.
      This studio presents the accepted, precomputed evidence; it runs no optimization.</p>
  </header>

  <section class="block">
    <h2>Research problem</h2>
    <p>The interface is a graph whose vertices are semantic color roles (background, panel, text, button, status and chart colors).
      Each role has its original color and a finite candidate set of K = 8 or 16 colors from an HSL-lightness rule. Edges mark role
      pairs that must stay distinguishable or legible. The benchmark consists of three versioned Bootswatch 5.3.8 dashboards
      (Flatly, Darkly, Lux) with 11 roles each, giving six instances with 10<sup>9.93</sup> (K = 8) to 10<sup>13.25</sup> (K = 16) assignments.</p>
    <h3>Three objectives</h3>
    ${table([
      { key: "o", label: "Objective" }, { key: "dir", label: "Direction" }, { key: "def", label: "Definition" }, { key: "unit", label: "Unit" },
    ], objectives)}
    <h3>Hard constraints</h3>
    <ul>
      <li>WCAG contrast ratios on the annotated text and component contexts (8 per dashboard). Passing them is not a WCAG conformance claim.</li>
      <li>A critical-separation floor of 5 ΔE00 between status colors in every simulated scenario.</li>
      <li>Exactly one candidate per role.</li>
    </ul>
  </section>

  <section class="block">
    <h2>Key findings ${precomputed()}</h2>
    <ol class="findings">
      ${d.claims.map((c) => `<li><span class="cid">${esc(c.claim_id)}</span><div>
        <div>${esc(c.academic_claim)}</div>
        <div class="res">${esc(c.exact_numerical_result)} <span class="muted small">(${esc(c.unit)})</span></div>
        <div class="small">Status: ${esc(c.certification_status)}</div>
        <div class="lim">Limitation: ${esc(c.scientific_limitation)}</div>
      </div></li>`).join("")}
    </ol>
    <p class="muted small">Claim identifiers refer to <code>paper/evidence/CLAIM_LEDGER.csv</code>, which lists the source artifact, field and reproduction command of each value.</p>
  </section>

  <section class="block">
    <h2>Defensible contributions</h2>
    <ol>
      <li>A graph-based tri-objective formulation of semantic palette recoloring under hard contrast and critical-separation constraints.</li>
      <li>Exact, certified solution methods: a complete Pareto set for one instance (Darkly, K = 8), certified additive ε-covers for 13 instance–tolerance runs, and proofs of soundness, coverage and termination. These are problem-specific adaptations of established techniques, not new general-purpose algorithms.</li>
      <li>Independent second-solver certification (OR-Tools CP-SAT) of optimality, member nondominance for the stated checkpoints, completeness and ε-coverage, with negative controls.</li>
      <li>Quantified evidence on the cost of ignoring color-vision deficiency, robustness to model assumptions and comparisons with exact, heuristic, evolutionary and practical baselines.</li>
      <li>A reproducible pipeline from rendered interfaces to verified palettes, with negative results reported.</li>
    </ol>
  </section>

  <section class="block">
    <h2>Scope of the evidence</h2>
    <ul>
      <li>Color-vision deficiency is <strong>simulated</strong>; no human, clinical or usability outcome was measured for the optimized palettes.</li>
      <li>Power values are <strong>modeled</strong> for a historical device; no energy, battery or physical power saving is claimed.</li>
      <li>Only Darkly, K = 8 has a complete exact Pareto set. Other sets are certified ε-covers, partial certified sets or samples.</li>
      <li>Optimality statements refer to the encoded candidate-domain problem, not to all possible colors.</li>
    </ul>
  </section>`;
}
