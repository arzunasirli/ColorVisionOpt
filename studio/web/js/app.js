// Hash router. Each render gets its own detached container, so a view that finishes late (after the user navigated on)
// can only write into a container that is no longer attached, never into the active view.
import { errorBox, tooltip } from "./util.js";
import overview from "./views/overview.js";
import optimization from "./views/optimization.js";
import compare from "./views/compare.js";
import pareto from "./views/pareto.js";
import evidence from "./views/evidence.js";

const ROUTES = { overview, optimization, compare, pareto, evidence };
const TITLES = { overview: "Overview", optimization: "Optimization", compare: "Comparison", pareto: "Pareto Explorer", evidence: "Research evidence" };
const ALIASES = { lab: "optimization", analyze: "optimization", results: "evidence", certificates: "evidence" };
const view = document.getElementById("view");

function parse() {
  const [raw, q] = location.hash.replace(/^#\/?/, "").split("?");
  const params = new URLSearchParams(q || "");
  let name = raw;
  if (ALIASES[raw]) {
    if (raw === "results" || raw === "certificates") params.set("tab", raw);
    name = ALIASES[raw];
    history.replaceState(null, "", `#/${name}?${params}`);   // canonical address; no extra render
  }
  return { name: ROUTES[name] ? name : "optimization", params };   // Optimization is the landing page
}

export function go(name, params = {}) {
  location.hash = `#/${name}?${new URLSearchParams(params)}`;
}
export function replaceParams(name, params = {}) {
  history.replaceState(null, "", `#/${name}?${new URLSearchParams(params)}`);
}

let token = 0;
async function render() {
  const { name, params } = parse();
  const mine = ++token;
  const isCurrent = () => mine === token;
  document.querySelectorAll("nav a, .evidence-link").forEach((a) => (a.dataset.route === name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  document.title = `${TITLES[name]} — ColorVisionOpt Studio`;
  tooltip.hide();
  view.removeAttribute("data-ready");
  const holder = document.createElement("div");
  holder.className = "view-holder";
  holder.innerHTML = '<p class="muted">Loading…</p>';
  view.replaceChildren(holder);
  try {
    await ROUTES[name](holder, params, { isCurrent });
  } catch (e) {
    if (isCurrent()) holder.innerHTML = errorBox(e.message);
  }
  if (isCurrent()) view.dataset.ready = location.hash;   // render-complete marker for automation
}

window.addEventListener("hashchange", render);
render();
