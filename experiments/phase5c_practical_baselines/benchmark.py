"""Render practical palettes and audit them against the accepted manual graphs."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
from time import perf_counter, time

STARTED=perf_counter()

import numpy as np
from playwright.sync_api import sync_playwright

from benchmarks import common
from colorvisionopt.color_metrics import delta_e_2000,hex_to_srgb
from experiments import render_themes as themes
from experiments.audit_phase1c import ROLE_SELECTORS, DOM_PAINTS
from experiments.render_phase2a import contrast_observations, css_rgb
from experiments.phase4d_real_interfaces import benchmark as p4, design, model, render
from math9b.core import scenario_labs,CONFIGS
from oled_model import powertutor_model as power
from triobjective.run_math5 import P_REF
from triobjective.run_math5 import Q
from verification import enumeration_oracle as oracle

from . import baselines, certificates

HERE=Path(__file__).resolve().parent
ROOT=common.ROOT
P3=ROOT/"experiments/phase3a"
P4=ROOT/"experiments/phase4d_real_interfaces/results"
INTERFACES=("flatly","darkly","lux","shop","admin")
KS=(8,16)
CATEGORIES=("minimum_deviation","maximum_separation","minimum_power","balanced")


def read(path):
    return json.loads(path.read_text())


def palette_rgb(palette):
    return {r:tuple(bytes.fromhex(v[1:])) for r,v in palette.items()}


def dashboard_config(graph):
    roles={r:design.role(s,"color" if p=="color" else "background-color") for r,(s,p) in ROLE_SELECTORS.items()}
    contexts=[design.context(c["id"],c["selector"],c["foreground"],c["background"],c["minimum_ratio"])
              for c in graph["contrast_contexts"]]
    return {"roles":roles,"contexts":contexts,"edges":[(e["left"],e["right"],e.get("critical_floor_delta_e") is not None)
             for e in graph["separation_edges"]]}


def get_inputs(interface):
    cases={}
    for k in KS:
        cid=f"{interface}-{k}"
        if interface in design.INTERFACES:
            base=read(P4/"instances"/f"{cid}.json")
            config,tables=base["annotations"],base["tables"]
            inst=oracle.parse_instance(base["milp"])
            domains=tables["domains"]
            levels=[v*10 for v in tables["levels"]]
            held,areas=tables["held_mW_per_pixel"],tables["area_weights"]
        else:
            case,_,areas,held=common.instance(cid)
            raw=read(ROOT/"triobjective/instances"/f"{cid}.json")
            inst=oracle.parse_instance(raw)
            config=dashboard_config(case.graph)
            domains={r:[case.domains[r][c] for c in d] for r,d in zip(inst.roles,inst.candidates,strict=True)}
            levels=[v*10 for v in case.levels]
        cases[k]={"instance":inst,"config":config,"domains":domains,"levels":levels,
                  "areas":areas,"held":held}
    return cases


def dashboard(browser,name,original):
    manifest=themes.load_manifest()
    asset=manifest["themes"][name]
    css=(themes.assets_directory(manifest)/asset["local_path"]).read_bytes()
    themes.verify_asset(css,asset)
    context=browser.new_context(**themes.SETTINGS)
    context.route("**/*",lambda route:route.abort())
    page=context.new_page()
    page.set_content(themes.FIXTURE.read_text().replace("<!-- bootswatch-css -->",f"<style>{css.decode()}</style>",1))
    page.evaluate("mode=>{document.documentElement.dataset.bsTheme=mode}", "dark" if name=="darkly" else "light")
    page.evaluate("document.fonts.ready.then(() => true)")
    themes.screenshot(page,palette_rgb(original))
    return context,page


def render_audit(page,interface,palette,config,signature,override=True):
    expected=palette_rgb(palette)
    if interface in design.INTERFACES:
        if override:
            render.paint(page,config["roles"],expected)
        if render.extract(page,config["roles"])!=expected:
            raise ValueError("Computed paint differs")
        audit=model.evaluate_dom(config["contexts"],render.context_samples(page,config["contexts"]),palette)
        png=page.screenshot(**render.SCREENSHOT)
    else:
        png=themes.screenshot(page,expected)
        contexts=[{**c,"font_px":None,"selector":c["selector"]+" span" if c["id"]=="chart-ticks" else c["selector"],
                    "criterion":"1.4.11" if c["id"]=="chart-bars" else "1.4.3"} for c in config["contexts"]]
        observed=page.evaluate(DOM_PAINTS,{"roles":ROLE_SELECTORS,"contexts":contexts})
        if any(not paints or any(css_rgb(p)!=expected[r] for p in paints) for r,paints in observed["rolePaints"].items()):
            raise ValueError("Computed dashboard role colors differ")
        audit=contrast_observations(contexts,observed["contextPaints"],expected)
    observed_signature=render.signature(page)
    changed=[key for key,digest in observed_signature.items() if digest!=signature[key]]
    if changed:
        raise ValueError(f"{interface}: signature changed in {changed}")
    return png,audit


def metric(palette,original,config):
    roles=list(original)
    labs=scenario_labs(np.array([hex_to_srgb(palette[r]) for r in roles]))
    base=scenario_labs(np.array([hex_to_srgb(original[r]) for r in roles]))["normal"]
    fidelity=float(np.mean(delta_e_2000(labs["normal"],base)))
    indices={r:i for i,r in enumerate(roles)}
    values={s:{f"{a}/{b}":float(delta_e_2000(v[indices[a]],v[indices[b]]))
               for a,b,_ in config["edges"]} for s,v in labs.items()}
    hard={f"{a}/{b}" for a,b,c in config["edges"] if c}
    failures={s:sorted(r for r in hard if e[r]<5) for s,e in values.items()}
    primary=sorted({r for s in baselines.PRIMARY for r in failures[s]})
    return {"primary_worst_delta_e00":min(min(values[s].values()) for s in baselines.PRIMARY),
            "extended_worst_delta_e00":min(min(v.values()) for v in values.values()),
            "scenario_separation":{s:min(v.values()) for s,v in values.items()},
            "pair_scenario_separation":values,"fidelity_delta_e00":fidelity,
            "critical_failures":primary,"extended_critical_failures":failures}


def encoded(instance,palette,feasible,metrics):
    domains=instance["domains"]
    outside=[r for r,c in palette.items() if c not in domains[r]]
    if outside:
        return None,outside
    inst=instance["instance"]
    x={r:inst.candidates[i][domains[r].index(palette[r])] for i,r in enumerate(inst.roles)}
    checked=oracle.evaluate(inst,x)
    if checked.feasible != feasible:
        raise ValueError(f"Encoded and raw feasibility disagree ({checked.violations})")
    rank,fid,pow_=checked.objectives
    if abs(instance["levels"][rank]-metrics["primary_worst_delta_e00"])>1e-10:
        raise ValueError("Raw separation disagrees with ordinal encoding")
    if abs(fid/1e6-metrics["fidelity_delta_e00"])>len(x)/2e6+1e-12:
        raise ValueError("Encoded fidelity outside rounding bound")
    approx=power.interface_power(instance["areas"],palette_rgb(palette),instance["held"])
    if abs(pow_*P_REF/Q-approx)>(len(x)+1)*P_REF/Q/2+1e-12:
        raise ValueError("Encoded power outside rounding bound")
    return checked.objectives,[]


def evaluate_page(page,output,name,jobs,cases,original,signature):
    records=[]
    config=cases[8]["config"]
    for method,k,category,palette,repair_info,saved in jobs:
        t=perf_counter()
        png,audit=render_audit(page,name,palette,config,signature,override=method!="original")
        image=render.read_rgb(png)
        full=render.render_power(image)
        metrics=metric(palette,original,config)
        bad=[key for key,v in audit.items() if not v["passes"]]
        feasible=not bad and not metrics["critical_failures"]
        vector,outside=encoded(cases[k],palette,feasible,metrics) if k else (None,[])
        membership={K:all(c in cases[K]["domains"][r] for r,c in palette.items()) for K in KS}
        saved_check=None
        if saved is not None:
            if not feasible or tuple(saved["encoded"])!=tuple(vector):
                raise ValueError(f"Saved palette validation failed on {name}-{k} {category}")
            archive=saved["render"]
            saved_check={"path":str(archive.relative_to(ROOT)),
                         "accepted_modeled_mW_per_pixel":saved["full"],
                         "fresh_minus_accepted_mW_per_pixel":full-saved["full"]}
            if archive.is_file():
                pixels=np.any(image!=render.read_rgb(archive.read_bytes()),axis=-1)
                ys,xs=np.nonzero(pixels)
                saved_check["different_pixels"]=int(xs.size)
                saved_check["difference_bounds_xyxy"]=([int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]
                                                        if xs.size else None)
            if name!="admin" and (abs(saved["full"]-full)>1e-12 or saved_check.get("different_pixels",0)):
                raise ValueError("Fresh and saved render or modeled power differ")
        sub=f"{method}-{k or 'rgb'}"+(f"-{category}" if category else "")
        path=output/"renders"/name/f"{sub}.png"
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(png)
        records.append({"interface":name,"instance":f"{name}-{k}" if k else f"{name}-rgb","method":method,
                        "category":category,"k":k,"comparison_setting":"candidate_domain" if k else "practical_rgb",
                        "palette":palette,**metrics,"annotated_wcag_failures":bad,"wcag":audit,"feasible":feasible,
                        "encoded":vector,"outside_domain_roles":outside,"domain_membership":membership,
                        "full_modeled_mW_per_pixel":full,
                        "render_path":str(path.relative_to(output)),
                        "structure_preserved":True,"baseline_runtime_s":repair_info.get("runtime_s"),
                        "render_evaluation_s":perf_counter()-t,"repair":repair_info,
                        "accepted_render_check":saved_check})
    return records


def jobs(name,cases,original):
    yield "original",None,None,original,{"runtime_s":0.},None
    for k in (None,*KS):
        for method in baselines.METHODS:
            palette,stats=baselines.repair(cases[8]["config"],original,method,
                                           cases[k]["domains"] if k else None)
            yield method,k,None,palette,stats,None
    if name in design.INTERFACES:
        rows=read(P4/"render_results.json")
        for row in rows:
            if row["interface"]!=name or row["palette"]=="original":
                continue
            yield "saved",row["candidate_count"],row["palette"],row["hex"],{},{
                "encoded":row["objectives"],"full":row["modeled_full_render_mW_per_pixel"],
                "render":P4/row["render_path"]}
    else:
        selections=read(ROOT/"triobjective/results/math5_selected_palettes.json")["palettes"]
        with (P3/"results.csv").open() as stream:
            rows=[r for r in csv.DictReader(stream) if r["theme"]==name and r["selection"]!="original"]
        for row in rows:
            selection=selections[row["instance"]][row["selection"]]
            k=int(row["instance"].split("-")[-1])
            yield "saved",k,row["selection"],selection["assignment_hex"],{},{
                "encoded":selection["encoded"],
                "full":float(row["full_mW_per_pixel"]),"render":P3/row["render"]}


def save_csv(path,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w",newline="") as s:
        w=csv.DictWriter(s,fieldnames=fields,lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k:json.dumps(v,separators=(",",":")) if isinstance(v,(list,tuple,dict)) else v for k,v in r.items()})


def flatten(r):
    exclude={"wcag","pair_scenario_separation","repair","extended_critical_failures"}
    return {**{k:v for k,v in r.items() if k not in exclude},
            "wcag_failure_count":len(r["annotated_wcag_failures"]),
            "critical_failure_count":len(r["critical_failures"]),
            "extended_scenario_floor_failures":sum(map(len,r["extended_critical_failures"].values()))}


def overdue(_sig,_frame):
    raise TimeoutError("Experiment reached 300 seconds; completed interface results are saved")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"results")
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()) and not args.resume:
        parser.error("Use an empty output directory")
    signal.signal(signal.SIGALRM,overdue)
    previous_s=max(0.,time()-out.stat().st_birthtime) if args.resume else 0.
    signal.setitimer(signal.ITIMER_REAL,max(.001,300-(perf_counter()-STARTED)-previous_s))
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH",str(themes.BROWSER_CACHE))
    completed=[name for name in INTERFACES if (out/f"{name}.json").exists()] if args.resume else []
    records=[r for name in completed for r in read(out/f"{name}.json")["rows"]]
    references=read(out/"tradeoffs.json") if completed else []
    try:
        with sync_playwright() as p:
            browser,info=p4.browser_session(p)
            for name in INTERFACES:
                if name in completed:
                    continue
                cases=get_inputs(name)
                original={r:d[0] for r,d in cases[8]["domains"].items()}
                context,page=(render.load_page(browser,name) if name in design.INTERFACES
                              else dashboard(browser,name,original))
                if name in design.INTERFACES and render.extract(page,cases[8]["config"]["roles"])!=palette_rgb(original):
                    raise ValueError("Original source role paints changed")
                page.screenshot(**render.SCREENSHOT)
                if name=="admin":
                    page.wait_for_timeout(1100)
                signature=render.signature(page)
                fresh=evaluate_page(page,out,name,jobs(name,cases,original),cases,original,signature)
                context.close()
                records+=fresh
                references+=certificates.compare(fresh,{f"{name}-{k}":c for k,c in cases.items()})
                p4.save(out/f"{name}.json",{"layout_signature":signature,"rows":fresh})
                save_csv(out/"baseline_results.csv",list(map(flatten,records)))
                save_csv(out/"tradeoffs.csv",references)
                p4.save(out/"tradeoffs.json",references)
                print(name,len(fresh),"audited palettes",flush=True)
            browser.close()
        from .figures import generate
        generate(out,records)
        p4.save(out/"receipt.json",{"elapsed_s":perf_counter()-STARTED+previous_s,"wall_limit_s":300,
                "resume_wall_includes_interruption_s":previous_s,
                "browser":info,"completed_interfaces":INTERFACES,"rows":len(records),
                "baseline_design_sha256":sha256((HERE/"BASELINE_DESIGN.md").read_bytes()).hexdigest()})
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)


if __name__=="__main__":
    main()
