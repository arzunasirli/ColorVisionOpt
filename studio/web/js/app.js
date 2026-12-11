// Hash router. Each view is an async function (host, params) that renders from precomputed data.
import { errorBox, tooltip } from "./util.js";
import overview from "./views/overview.js";
import compare from "./views/compare.js";
import pareto from "./views/pareto.js";
import results from "./views/results.js";
import certificates from "./views/certificates.js";
import analyze from "./views/analyze.js";
import lab from "./views/lab.js";

const ROUTES = { overview, compare, pareto, results, certificates, analyze, lab };
const TITLES = { overview: "Overview", compare: "Visual comparison", pareto: "Pareto explorer", results: "Research results", certificates: "Certificates", analyze: "Interface analyzer", lab: "Optimization lab" };
const view = document.getElementById("view");

function parse() {
  const h = location.hash.replace(/^#\/?/, "");
  const [name, q] = h.split("?");
  return { name: ROUTES[name] ? name : "overview", params: new URLSearchParams(q || "") };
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
  document.querySelectorAll("nav a").forEach((a) => (a.dataset.route === name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  document.title = `${TITLES[name]} — ColorVisionOpt Studio`;
  view.removeAttribute("data-ready");
  tooltip.hide();
  view.innerHTML = '<p class="muted">Loading precomputed data…</p>';
  try {
    await ROUTES[name](view, params, { isCurrent: () => mine === token });
  } catch (e) {
    if (mine === token) view.innerHTML = errorBox(e.message);
  }
  // render-complete marker for automation; the hash identifies which state was rendered
  if (mine === token) view.dataset.ready = location.hash;
}

window.addEventListener("hashchange", render);
render();
