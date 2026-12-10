"""Export semantic graph proposals and optionally solve a supported local graph."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import mimetypes
from pathlib import Path
import signal
from time import perf_counter
from urllib.parse import unquote, urlsplit

import numpy as np
from scipy.optimize import linear_sum_assignment
from playwright.sync_api import sync_playwright

from benchmarks.backends import make_backend
from colorvisionopt.color_metrics import contrast_ratio, delta_e_2000, hex_to_srgb
from experiments.phase4d_real_interfaces import benchmark as prior, design, model, render
from experiments.audit_phase1c import ROLE_SELECTORS
from experiments import render_themes as themes
from math9b.core import scenario_labs
from solver_prototype import milp_prototype as solver
from triobjective.run_math5 import scalar_record
from . import extract

HERE = Path(__file__).resolve().parent


def local_page(browser, entry):
    entry = entry.resolve()
    if entry.is_dir():
        entry = entry / "index.html"
    root = entry.parent
    blocked = set()
    context = browser.new_context(**{**themes.SETTINGS, "viewport": design.VIEWPORT})

    def route_local(route):
        url = urlsplit(route.request.url)
        path = (root / unquote(url.path.lstrip("/"))).resolve()
        if (url.hostname != "cvo-local.test" or url.scheme != "https" or
                not path.is_relative_to(root) or not path.is_file()):
            blocked.add(url.hostname or url.scheme)
            route.abort()
        else:
            route.fulfill(body=path.read_bytes(),
                          content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    context.route("**/*", route_local)
    context.route_web_socket("**/*", lambda socket: socket.close())
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("https://cvo-local.test/" + entry.name, wait_until="networkidle", timeout=15000)
    page.evaluate("document.fonts.ready.then(() => true)")
    return context, page, blocked, errors


def dashboard(browser):
    manifest = themes.load_manifest()
    asset = manifest["themes"]["flatly"]
    data = (themes.assets_directory(manifest) / asset["local_path"]).read_bytes()
    themes.verify_asset(data, asset)
    context = browser.new_context(**themes.SETTINGS)
    context.route("**/*", lambda route: route.abort())
    page = context.new_page()
    page.set_content(themes.FIXTURE.read_text().replace("<!-- bootswatch-css -->", f"<style>{data.decode()}</style>"))
    page.evaluate("document.fonts.ready.then(() => true)")
    colors = {r: rgb for r, rgb in page.evaluate("""roles => Object.fromEntries(Object.entries(roles)
      .map(([r,[sel,prop]]) => [r,getComputedStyle(document.querySelector(sel))[prop]]))""",
      themes.ROLES).items()}
    themes.screenshot(page, {r: render.rgba(c)[0] for r, c in colors.items()})
    return context, page


def reference_config(key):
    if key in design.INTERFACES:
        return design.INTERFACES[key]
    d = json.loads((themes.ROOT / "data/derived/phase1c/graphs/flatly.json").read_text())
    roles = {r: design.role(sel, "color" if prop == "color" else "background-color")
             for r, (sel, prop) in ROLE_SELECTORS.items()}
    contexts = [design.context(c["id"], c["selector"], c["foreground"], c["background"],
                               c["minimum_ratio"]) for c in d["contrast_contexts"]]
    return {"roles":roles, "contexts":contexts,
            "edges":[(e["left"],e["right"],e.get("critical_floor_delta_e") is not None)
                     for e in d["separation_edges"]]}


def match_graph(page, proposed, ref):
    nodes = proposed["nodes"]
    roles = ref["roles"]
    codes = render.codes(roles, 29, 43)
    render.paint(page, roles, codes)
    atoms = [(o["path"], n["property"]) for n in nodes.values() for o in n["occurrences"]]
    sampled = page.evaluate("""atoms => atoms.map(([p,k]) => getComputedStyle(document.querySelector(p)).getPropertyValue(k))""", atoms)
    page.evaluate("document.getElementById('cvo-palette-css').remove()")
    page.wait_for_timeout(200)
    targets = defaultdict(set)
    lookup = {render.to_hex(c):r for r,c in codes.items()}
    for atom, value in zip(atoms, sampled, strict=True):
        refname = lookup.get(extract.parsed(value)[0])
        if refname:
            targets[refname].add(atom)
    auto = {k:{(o["path"],v["property"]) for o in v["occurrences"]} for k,v in nodes.items()}
    names, rn = list(auto), list(roles)
    hits = np.array([[len(auto[a]&targets[b]) for b in rn] for a in names])
    weights = [[len(auto[a]&targets[b])/max(1,len(auto[a]|targets[b])) for b in rn] for a in names]
    weights = np.asarray(weights).reshape(len(names),len(rn))
    ix, jx = linear_sum_assignment(-weights)
    mapping = {names[i]:rn[j] for i,j in zip(ix,jx) if weights[i,j]>=.5}
    def compare(predicted, expected):
        tp=len(predicted&expected); fp=len(predicted-expected); fn=len(expected-predicted)
        return {"tp":tp,"fp":fp,"fn":fn,"precision":tp/(tp+fp) if tp+fp else None,
                "recall":tp/(tp+fn) if tp+fn else None,"f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    def mapped(name):
        # Keep unmatched proposals distinct from the reference namespace.
        return mapping.get(name, name)
    edge_expected={tuple(sorted([a,b])) for a,b,_ in ref["edges"]}
    edge_pred={tuple(sorted([mapped(e["left"]),mapped(e["right"])])) for e in proposed["edges"]
               if e["confidence"]=="supported"}
    contrast_expected={(c["foreground"],c["background"],c["minimum_ratio"]) for c in ref["contexts"]}
    contrast_pred={(mapped(c["foreground"]),mapped(c["background"]),c["minimum_ratio"])
                   for c in proposed["contexts"] if c["confidence"]=="supported"}
    return {"role_matching":compare({mapping.get(r,r) for r in nodes}, set(roles)), "mapping":mapping,
            "splits":{b:[a for a in names if auto[a]&targets[b]] for b in rn
                      if sum(bool(auto[a]&targets[b]) for a in names)>1},
            "merges":{a:[b for b in rn if auto[a]&targets[b]] for a in names
                      if sum(bool(auto[a]&targets[b]) for b in rn)>1},
            "reference_roles_without_visible_atoms":[r for r in rn if not targets[r]],
            "separation":compare(edge_pred,edge_expected),"contrast":compare(contrast_pred,contrast_expected)}


def reference_audit(page, ref):
    def values(sel, prop):
        return page.evaluate("""([sel,prop]) => [...new Set([...document.querySelectorAll(sel)]
                .map(el=>getComputedStyle(el).getPropertyValue(prop)))]""",[sel,prop])
    palette = {}
    for role,spec in ref["roles"].items():
        candidates=[extract.parsed(v) for v in values(spec["selector"],spec["property"])]
        if not candidates or any(c is None or a!=1 for c,a in candidates):
            return {"status":"unsupported reference role paint","role":role}
        palette[role]=[hex_to_srgb(c) for c,a in candidates]
    labs={r:scenario_labs(np.asarray(v)) for r,v in palette.items()}
    edges=[]
    for a,b,hard in ref["edges"]:
        value=min(float(np.min(delta_e_2000(labs[a][s][:,None],labs[b][s][None,:]))) for s in model.PRIMARY)
        edges.append({"pair":[a,b],"delta_e00":value,"critical":hard})
    audit=[]
    for c in ref["contexts"]:
        fg,bg=[palette.get(c[k]) or [hex_to_srgb(c[k])] for k in ("foreground","background")]
        graphic = c["id"] == "chart-bars"
        samples = render.context_samples(page, [c])[c["id"]]
        if graphic:
            samples = page.evaluate("""sel => [...document.querySelectorAll(sel)].map(el => {
                const layers=[];
                for(let n=el.parentElement;n;n=n.parentElement) layers.unshift(getComputedStyle(n).backgroundColor);
                return {foreground:getComputedStyle(el).backgroundColor,layers};
            })""", c["selector"])
        ratios=[]
        for sample in samples:
            paint,opacity=render.rgba(sample["foreground"])
            backdrop=render.composite(sample["layers"])
            ratios.append(float(contrast_ratio(np.asarray(paint)/255*opacity+backdrop*(1-opacity),backdrop)))
        value=min(ratios) if ratios else float(np.min(model.design_contrast(
            c,np.asarray(fg)[:,None],np.asarray(bg)[None,:])))
        audit.append({"id":c["id"],"ratio":value,"required":c["minimum_ratio"],"passes":value>=c["minimum_ratio"]})
    return {"status":"evaluated", "contrast":audit,"edges":edges,
            "raw_worst":min(e["delta_e00"] for e in edges),
            "split_roles":[r for r,v in palette.items() if len(v)>1],
            "critical_violations":[e["pair"] for e in edges if e["critical"] and e["delta_e00"]<5],
            "failed_wcag":[c["id"] for c in audit if not c["passes"]]}


def compile_graph(g):
    roles = {}
    edge_pairs = {}
    for e in g["edges"]:
        a,b=e["left"],e["right"]
        if e["confidence"]=="supported" and a!=b and all(g["nodes"][r]["editable"] for r in (a,b)):
            pair=tuple(sorted((a,b)))
            edge_pairs[pair]=edge_pairs.get(pair,False) or e["critical"]
    active=set(r for pair in edge_pairs for r in pair)
    good=[c for c in g["contexts"] if c["confidence"]=="supported"]
    if not active:
        raise ValueError("No supported separation edge. Confirm an edge or provide a correction.")
    active|={r for c in good if active.intersection((c["foreground"],c["background"]))
             for r in (c["foreground"],c["background"]) if r in g["nodes"] and g["nodes"][r]["editable"]}
    if len(active)>32:
        raise ValueError(f"Editable role cap exceeded ({len(active)} > 32)")
    for r,n in g["nodes"].items():
        if r in active:
            roles[r]=design.role(n["selector"],n["property"],"warning" if n["kind"]=="status" else "background")
    contexts=[]
    for c in good:
        if not active.intersection((c["foreground"],c["background"])):
            continue
        row=dict(c)
        for prop in ("foreground","background"):
            v=row[prop]
            if v not in active and v in g["nodes"]:
                row[prop]=g["nodes"][v]["hex"]
        if None not in (row["foreground"],row["background"]):
            contexts.append(row)
    return {"roles":roles,"contexts":contexts,"edges":[(*p,v) for p,v in edge_pairs.items()]}


def solve_page(page, target, g, ref, original, deadline):
    config=compile_graph(g)
    roles=config["roles"]
    colors=render.extract(page,roles)
    signature=render.signature(page)
    masks,markers=render.measure(page,roles)
    areas=render.count(original,masks,colors,markers)
    full=render.render_power(original)
    spec, info=model.build(config,colors,areas,full,8)
    prior.save(target/"instance.json",{"config":config,"solver":spec,"tables":info,"pixel_counts":areas})
    inst=solver.parse_instance(spec)
    start=perf_counter()
    result=solver.lexicographic_optimum(inst,(1,2,3),"threshold",min(12,max(0,deadline-start)),
                                       make_backend(presolve=False,reduce_coefficients=True))
    out={"status":result.status,"certified":result.certified,"solve_s":perf_counter()-start,
         "solver_stages":[scalar_record(s) for s in result.steps],
         "editable_roles":len(roles),"coverage":sum(areas[r] for r in roles)/sum(areas.values())}
    prior.save(target/"solve.json",out)
    if not result.certified:
        return out
    point=model.evaluate(config,inst,info,result.assignment,objectives=result.objectives)
    rgba={k:tuple(bytes.fromhex(v[1:])) for k,v in point["hex"].items()}
    render.paint(page,roles,rgba)
    if render.extract(page,roles)!=rgba or render.signature(page)!=signature:
        raise ValueError("Computed optimized paints or page structure differ")
    css=page.locator("#cvo-palette-css").text_content()
    (target/"override.css").write_text(css+"\n")
    image=prior.screenshot(page,target/"after.png")
    live_rows = {r["path"]: r for r in page.evaluate(extract.DOM.read_text())["rows"]}
    observed = []
    for c in config["contexts"]:
        row = live_rows[c["path"]]
        graphic = c.get("paint") == "background-color"
        rgb, alpha = render.rgba(row["bg" if graphic else "fg"])
        bg = render.composite([x["color"] for x in reversed(row["chain"][int(graphic):])])
        ratio = float(contrast_ratio(np.asarray(rgb)/255*alpha+bg*(1-alpha),bg))
        observed.append({"id":c["id"],"observed_ratio":ratio,"threshold":c["minimum_ratio"],
                         "passes":ratio>=c["minimum_ratio"]})
    out.update(point=point,observed_compiled_contexts=observed,
               full_render_modeled_power=render.render_power(image),
               structure_preserved=True,reference_after=reference_audit(page,ref) if ref else None)
    prior.save(target/"solve.json",out)
    return out


def coverage(page, g, original):
    roles = {k:design.role(n["selector"],n["property"]) for k,n in g["nodes"].items() if n["editable"]}
    if not roles or len(roles)>128:
        return {"status":"abstained: empty or over 128 paints"}
    c=render.extract(page,roles)
    masks, markers=render.measure(page,roles)
    counts=render.count(original,masks,c,markers)
    return {"solid":sum(counts[r] for r in roles)/sum(counts.values()),"counts":counts}


def process(page, dest, key, deadline, patch=None):
    started=perf_counter()
    obs=page.evaluate(extract.DOM.read_text())
    raw=extract.graph(obs)
    elapsed=perf_counter()-started
    prior.save(dest/"dom.json",obs)
    prior.save(dest/"graph.json",raw)
    original=prior.screenshot(page,dest/"before.png")
    sig=render.signature(page)
    ref=reference_config(key) if key else None
    stats={"extract_s":elapsed,"visible_elements":len(obs["rows"]),"nodes":len(raw["nodes"]),
           "fixed_nodes":sum(not n["editable"] for n in raw["nodes"].values()),
           "ambiguous_edges":sum(e["confidence"]=="ambiguous" for e in raw["edges"]),
           "ambiguous_contexts":sum(c["confidence"]=="ambiguous" for c in raw["contexts"]),
           "warning_count":len(raw["warnings"]),"correction":bool(patch),
           "original_modeled_power":render.render_power(original)}
    stats["coverage"]=coverage(page,raw,original)
    if ref:
        stats["reference_before"]=reference_audit(page,ref)
        stats["automatic_match"]=match_graph(page,raw,ref)
    if render.signature(page)!=sig:
        raise ValueError("Inspection changed page structure")
    if patch:
        try:
            compile_graph(raw)
            stats["automatic_compile"]="supported"
        except ValueError as error:
            stats["automatic_compile"]=str(error)
    g=extract.correct(raw,patch) if patch else raw
    if patch:
        prior.save(dest/"graph_corrected.json",g)
        if ref:
            stats["corrected_match"]=match_graph(page,g,ref)
    prior.save(dest/"evaluation.json",stats)
    try:
        stats["optimization"]=solve_page(page,dest,g,ref,original,deadline)
    except ValueError as error:
        stats["optimization"]={"status":"abstained","reason":str(error)}
    prior.save(dest/"evaluation.json",stats)
    return stats


def plot(dest,key,g):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import networkx as nx
    G=nx.Graph()
    for edge in g["edges"]:
        if edge["confidence"]=="supported":
            G.add_edge(edge["left"],edge["right"])
    for c in g["contexts"]:
        if c["confidence"]=="supported" and c["background"] in g["nodes"]:
            G.add_edge(c["foreground"],c["background"])
    fig,ax=plt.subplots(figsize=(8,5),layout="constrained")
    if G:
        pos=nx.spring_layout(G,seed=4)
        n=g["nodes"]
        nx.draw_networkx(G,pos,ax=ax,node_size=280,edge_color="#919aa5",
                         node_color=[n[v]["hex"] or "#eeeeee" for v in G],
                         edgecolors="#344861",linewidths=.7,with_labels=False)
        for v,(x,y) in pos.items():
            ax.text(x,y+.05,v,fontsize=7,ha="center")
    else:
        ax.text(.5,.5,"No supported relationships",ha="center")
    ax.set_title(f"{key} · supported separation and contrast proposals")
    ax.axis("off")
    fig.savefig(dest/"graph.pdf",metadata={"CreationDate":None})
    plt.close(fig)


def timeout(_sig,_frame):
    raise TimeoutError("Phase 5A reached 300-second deadline; saved partial outputs remain")


def main():
    import os,time
    wall=time.perf_counter()
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--reference-suite",action="store_true")
    mode.add_argument("--input",type=Path)
    parser.add_argument("--corrections",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("Use an empty output path")
    if args.input and (args.input.resolve()==out or out.is_relative_to(
            args.input.resolve() if args.input.is_dir() else args.input.resolve().parent)):
        parser.error("Keep output outside the source project")
    patch=json.loads(args.corrections.read_text()) if args.corrections else {}
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH",str(themes.BROWSER_CACHE))
    signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,300-(perf_counter()-wall)))
    out.mkdir(parents=True,exist_ok=True)
    results={}
    try:
        with sync_playwright() as pw:
            browser, info=prior.browser_session(pw)
            for key in (("dashboard","shop","admin") if args.reference_suite else ("local",)):
                dest=out/key
                if key=="local":
                    ctx,page,blocked,errors=local_page(browser,args.input)
                    if blocked or errors:
                        prior.save(dest/"loading_warnings.json",{"blocked_hosts":sorted(blocked),"script_errors":errors})
                        results[key]={"optimization":{"status":"abstained","reason":"Incomplete local resource load"}}
                        ctx.close()
                        continue
                else:
                    ctx,page=dashboard(browser) if key=="dashboard" else render.load_page(browser,key)
                results[key]=process(page,dest,None if key=="local" else key,wall+300,
                                     patch if key=="local" else patch.get(key))
                ctx.close()
                plot(dest,key,json.loads((dest/"graph.json").read_text()))
                print(key,results[key]["optimization"]["status"],flush=True)
            browser.close()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        prior.save(out/"receipt.json",{"elapsed_s":perf_counter()-wall,"limit_s":300,
              "rules_sha256":sha256((HERE/"RULES.md").read_bytes()).hexdigest(),
              "implementation_sha256":sha256((HERE/"extract.py").read_bytes()+extract.DOM.read_bytes()).hexdigest(),
              "browser":locals().get("info"),"interfaces":results})


if __name__=="__main__":
    main()
