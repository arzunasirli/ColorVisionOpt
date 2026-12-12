import { getJSON, esc, fmt, int, precomputed } from "../util.js";

const median = (a) => { const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };

export default async function overview(host) {
  const [cert, res] = await Promise.all([getJSON("data/certificates.json"), getJSON("data/results.json")]);
  const bal = res.price_of_ignoring_cvd.rows.filter((r) => r.budget === "balanced").map((r) => r.loss_dE00);
  const covers = cert.covers.filter((c) => !c.partial), ok = covers.filter((c) => c.encoded === "CERTIFIED_COVERED").length;
  host.innerHTML = `
  <header class="page overview-hero"><span class="eyebrow">COLOR OPTIMIZATION LABORATORY</span>
    <h1>Color palettes that stay distinguishable under color-vision deficiency</h1>
    <p class="lede">The studio recolors the semantic color roles of an interface by choosing one candidate per role. It balances simulated color-deficient
      separation, fidelity to the original design and modeled display power, under hard contrast and critical-separation constraints.</p>
    <p class="actions"><a class="primary-link blue" href="#/optimization">Optimize an interface</a>
      <a class="plain-link" href="#/compare">Compare stored palettes</a> <a class="plain-link" href="#/evidence">Research evidence</a></p>
  </header>

  <section class="block objective-panel">
    <h2>Three objectives, two kinds of constraint</h2>
    <dl class="defs">
      <dt>Maximize separation</dt><dd>Minimum CIEDE2000 distance (raw ΔE00) over designated role pairs under normal vision and simulated protan, deutan and tritan vision.</dd>
      <dt>Minimize deviation</dt><dd>Equal-weight mean ΔE00 between each role's new and original color.</dd>
      <dt>Minimize modeled power</dt><dd>Area-weighted per-pixel power of a historical OLED model (µW/pixel); a model estimate, never a measurement.</dd>
      <dt>Constraints</dt><dd>WCAG contrast on annotated contexts and a 5 ΔE00 floor between critical status colors. Passing them is not a conformance claim.</dd>
    </dl>
  </section>

  <section class="block evidence-panel">
    <h2>Evidence at a glance ${precomputed()}</h2>
    <div class="stats">
      <div class="stat"><b>${fmt(median(bal), 1)} ΔE00</b><span>median separation lost by ignoring color-vision deficiency (balanced budgets, six instances)</span></div>
      <div class="stat"><b>${int(cert.darkly8.points)}</b><span>vectors in the complete, doubly certified Pareto set of one instance (Darkly, K = 8)</span></div>
      <div class="stat"><b>${ok} / ${covers.length}</b><span>completed additive ε-covers independently certified by a second solver</span></div>
      <div class="stat"><b>${int(cert.small.checks)} / ${int(cert.small.mismatches)}</b><span>cross-checks against exhaustive enumeration / mismatches</span></div>
    </div>
    <p class="small muted">Color-vision deficiency is simulated and power is modeled: no human outcome, energy saving or WCAG conformance is claimed.
      In the stored accepted-phase data shown here only Darkly, K = 8 has a complete exact Pareto set; later research phases added complete fronts for flatly-8, lux-8 and darkly-16 and certified partial fronts for flatly-16 and lux-16 (see the repository file paper/evidence/tables/final_results.csv, not served by the Studio).
      Details, negative findings and datasets are in <a href="#/evidence">Research evidence</a>.</p>
  </section>

  <section class="block workflow-panel">
    <h2>How the workflow runs</h2>
    <ol class="flow">
      <li><strong>Upload</strong> an HTML page or pick a bundled example.</li><li><strong>Analyze</strong> its semantic roles, relations and unsupported content.</li>
      <li><strong>Configure</strong> the objective order, semantic policy and role budget.</li><li><strong>Optimize</strong> with a certified solver and a rendered audit.</li>
      <li><strong>Compare</strong> before and after under four vision modes.</li><li><strong>Review</strong> uncertain relations and re-optimize on your decisions.</li>
      <li><strong>Verify</strong> with bound approvals.</li><li><strong>Export</strong> CSS only when the engine confirms readiness.</li>
    </ol>
  </section>`;
}
