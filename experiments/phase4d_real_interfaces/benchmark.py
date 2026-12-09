"""Acquire inputs separately, then prepare, optimize and render Phase 4D sequentially."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
from importlib.resources import files
import json
import os
from pathlib import Path
import platform
import signal
from time import perf_counter

import numpy as np
from playwright.sync_api import sync_playwright

from benchmarks.backends import make_backend
from experiments.render_themes import BROWSER_CACHE, CHROMIUM_ARGS
from solver_prototype import milp_prototype as solver
from triobjective.run_math5 import scalar_record
from verification.enumeration_oracle import dominates

from . import design, model, render

HERE = Path(__file__).resolve().parent
WALL_LIMIT = 300
CALL_LIMIT = 8


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def screenshot(page, path):
    data = page.screenshot(**render.SCREENSHOT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return render.read_rgb(data)


def browser_session(playwright):
    metadata = json.loads(files("playwright").joinpath("driver", "package", "browsers.json").read_text())
    expected = next(r for r in metadata["browsers"] if r["name"] == "chromium-headless-shell")
    browser = playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS)
    if browser.version != expected["browserVersion"]:
        raise ValueError(f"Unexpected Chromium version {browser.version}")
    return browser, {"chromium": browser.version, "revision": expected["revision"],
                     "playwright": version("playwright"), "viewport": design.VIEWPORT,
                     "device_scale": 1, "platform": platform.machine(),
                     "offlined_resources": True}


def selection_point(config, inst, tables, result, budgets=None):
    if result.assignment is None:
        return None
    checked = model.evaluate(config, inst, tables, result.assignment, objectives=result.objectives)
    if budgets and any(val > limit for val, limit in zip(result.objectives[1:], budgets, strict=True)):
        raise ValueError("Returned point violates an epsilon budget")
    return checked


def balance(points):
    unique = {tuple(p["objectives"]): p for p in points}
    front = [p for v, p in unique.items() if not any(dominates(u, v) for u in unique)]
    points = np.asarray([p["objectives"] for p in front], dtype=np.float64) * [-1, 1, 1]
    ideal = points.min(axis=0)
    ranges = np.ptp(points, axis=0)
    scaled = (points - ideal) / np.where(ranges == 0, 1, ranges)
    return front[min(range(len(front)), key=lambda i: (np.dot(scaled[i], scaled[i]), tuple(points[i])))], len(front)


def optimize(output, name, k, deadline):
    path = output / "instances" / f"{name}-{k}.json"
    case = json.loads(path.read_text())
    config, tables = case["annotations"], case["tables"]
    inst = solver.parse_instance(case["milp"])
    dest = output / "solves" / f"{name}-{k}.json"
    result = {"instance": f"{name}-{k}", "endpoint_calls": {}, "epsilon_calls": [], "representatives": {},
              "status": "running", "instance_sha256": sha256(path.read_bytes()).hexdigest()}
    started = perf_counter()
    back = make_backend(presolve=False, reduce_coefficients=True)
    points = []
    for category, order in design.ORDERS.items():
        began = perf_counter()
        call = solver.lexicographic_optimum(inst, order, "threshold",
                                           min(CALL_LIMIT, max(0, deadline - began)), back)
        p = selection_point(config, inst, tables, call)
        result["endpoint_calls"][category] = {
            "order": order, "status": call.status, "certified": call.certified, "notes": call.notes,
            "wall_s": perf_counter() - began, "stages": [scalar_record(step) for step in call.steps], "point": p,
        }
        if call.certified:
            points.append(p)
            result["representatives"][category] = p
        save(dest, result)
    if len(points) == len(design.ORDERS):
        vectors = np.asarray([p["objectives"] for p in points])
        lo, hi = vectors[:, 1:].min(axis=0), vectors[:, 1:].max(axis=0)
        r2, r3 = map(int, hi - lo)
        weights = (r3 or 1, r2 or 1)
        for fractions in design.SAMPLE_FRACTIONS:
            begun = perf_counter()
            budgets = [int(v) for v in np.rint(lo + np.asarray(fractions) * (hi - lo))]
            call = solver.epsilon_constraint(inst, *budgets, *weights, method="threshold",
                                             time_limit=min(CALL_LIMIT, max(0, deadline - begun)), backend=back)
            p = selection_point(config, inst, tables, call, budgets)
            result["epsilon_calls"].append({
                "fractions": fractions, "budgets": budgets, "weights": weights, "status": call.status,
                "certified": call.certified, "wall_s": perf_counter() - begun, "notes": call.notes,
                "stages": [scalar_record(call.stage1), scalar_record(call.stage2)], "point": p,
            })
            if call.certified:
                points.append(p)
            save(dest, result)
        selected, n = balance(points)
        result["representatives"]["balanced"] = selected
        result["certified_sampled_front_size"] = n
    result["status"] = "complete" if len(result["representatives"]) == 4 else "missing_certified_endpoint"
    result["wall_s"] = perf_counter() - started
    save(dest, result)
    print(f"{name}-{k}: {result['status']}; {len(result['representatives'])} representatives, "
          f"{result['wall_s']:.2f} s.", flush=True)
    return result


def prepare(output, browser):
    observations = {}
    for name, annotations in design.INTERFACES.items():
        context, page = render.load_page(browser, name)
        roles = annotations["roles"]
        colors = render.extract(page, roles)
        original_path = output / "renders" / name / "original.png"
        original = screenshot(page, original_path)
        baseline_signature = render.signature(page)
        if not np.array_equal(original, render.read_rgb(page.screenshot(**render.SCREENSHOT))):
            raise ValueError("Repeated original screenshot differs")
        dom = model.evaluate_dom(annotations["contexts"],
                                 render.context_samples(page, annotations["contexts"]),
                                 {r: render.to_hex(v) for r, v in colors.items()})
        masks, markers = render.measure(page, roles)
        if render.signature(page) != baseline_signature:
            raise ValueError("Diagnostic palette changed source structure")
        restored = render.read_rgb(page.screenshot(**render.SCREENSHOT))
        restored_changed_pixels = int(np.count_nonzero(np.any(original != restored, axis=2)))
        areas = render.count(original, masks, colors, markers)
        if any(not areas[r] for r in roles):
            raise ValueError(f"{name} has a declared paint with zero recognized pixels: {areas}")
        full = render.render_power(original)
        for k in (8, 16):
            raw, tables = model.build(annotations, colors, areas, full, k)
            path = output / "instances" / f"{name}-{k}.json"
            save(path, {"interface": name, "annotations": annotations, "tables": tables,
                        "original_role_pixels": areas, "milp": raw})
        render.export_simulations(original_path, original)
        context.close()
        observations[name] = {"original_signature": baseline_signature, "colors": colors, "original_dom_wcag": dom,
                              "original_pixel_counts": areas, "full_modeled_power": full,
                              "diagnostic_restore_changed_pixels": restored_changed_pixels}
        save(output / "original_observations.json", observations)
        print(f"{name}: {len(roles)} measured roles, {len(annotations['edges'])} separation edges.", flush=True)
    return observations


def final_renders(output, browser, observations, solves):
    rows = []
    for name, annotations in design.INTERFACES.items():
        context, page = render.load_page(browser, name)
        roles = annotations["roles"]
        colors = render.extract(page, roles)
        baseline = observations[name]
        orig_image = render.read_rgb((output / "renders" / name / "original.png").read_bytes())
        if not np.array_equal(orig_image, render.read_rgb(page.screenshot(**render.SCREENSHOT))):
            raise ValueError("Reopened source is not pixel reproducible")
        masks, markers = render.measure(page, roles)
        if render.count(orig_image, masks, colors, markers) != baseline["original_pixel_counts"]:
            raise ValueError("Measured solid areas differ from the accepted optimization coefficients")
        for k in (8, 16):
            cid = f"{name}-{k}"
            case = json.loads((output / "instances" / f"{cid}.json").read_text())
            inst = solver.parse_instance(case["milp"])
            original = model.evaluate(annotations, inst, case["tables"], ["c00"] * len(roles))
            rows.append({"interface": name, "candidate_count": k, "palette": "original", **original,
                         "modeled_full_render_mW_per_pixel": baseline["full_modeled_power"],
                         "observed_wcag": baseline["original_dom_wcag"],
                         "pixel_counts": baseline["original_pixel_counts"], "structure_preserved": True,
                         "render_path": f"renders/{name}/original.png", "certification": "original baseline"})
            for category, point in solves[cid]["representatives"].items():
                rgb = {r: tuple(bytes.fromhex(c[1:])) for r, c in point["hex"].items()}
                render.paint(page, roles, rgb)
                if render.extract(page, roles) != rgb or render.signature(page) != baseline["original_signature"]:
                    raise ValueError(f"{cid} {category}: paint, structure, canvas, text or geometry mismatch")
                dom = model.evaluate_dom(annotations["contexts"],
                                         render.context_samples(page, annotations["contexts"]), point["hex"])
                if not all(r["passes"] for r in dom.values()):
                    raise ValueError(f"{cid} {category}: rendered contrast failed")
                destination = output / "renders" / name / f"k{k}-{category}.png"
                image = screenshot(page, destination)
                counts = render.count(image, masks, rgb, markers)
                render.export_simulations(destination, image)
                endpoint = solves[cid]["endpoint_calls"].get(category, {})
                rows.append({"interface": name, "candidate_count": k, "palette": category, **point,
                             "modeled_full_render_mW_per_pixel": render.render_power(image),
                             "observed_wcag": dom, "pixel_counts": counts, "structure_preserved": True,
                             "certification": "certified endpoint" if endpoint else "certified sample selection",
                             "solver_wall_s": endpoint.get("wall_s", solves[cid]["wall_s"]),
                             "render_path": str(destination.relative_to(output))})
            save(output / "render_results.json", rows)
        context.close()
    return rows


def write_results(output, rows):
    def flatten(row):
        k = row["candidate_count"]
        colors = row["pixel_counts"]
        base = next(r for r in rows if r["interface"] == row["interface"] and r["candidate_count"] == k
                    and r["palette"] == "original")["modeled_full_render_mW_per_pixel"]
        actual = row["modeled_full_render_mW_per_pixel"]
        approx = row["approximated_power_mW_per_pixel"]
        return {
            **{name: row[name] for name in ("interface", "candidate_count", "palette", "certification",
                                          "feasible", "raw_worst_delta_e00", "extended_worst_delta_e00",
                                          "fidelity_delta_e00", "approximated_power_mW_per_pixel",
                                          "modeled_full_render_mW_per_pixel", "structure_preserved", "render_path")},
            **{f"worst_{s}": v for s, v in row["scenario_worst_delta_e00"].items()},
            "F1_rank": row["objectives"][0], "F2_encoded": row["objectives"][1], "F3_encoded": row["objectives"][2],
            "wcag_failures": len(row["failed_wcag_contexts"]),
            "minimum_wcag_ratio": min(v["minimum_observed"] for v in row["observed_wcag"].values()),
            "primary_critical_violations": sum(len(row["scenario_floor_violations"][s]) for s in model.PRIMARY),
            "extended_critical_violations": sum(map(len, row["scenario_floor_violations"].values())),
            "coverage_solid": 1 - (colors["blended"] + colors["unmapped"]) / sum(colors.values()),
            "blended_pixels": colors["blended"], "unmapped_pixels": colors["unmapped"],
            "modeled_power_change_pct": 100 * (actual / base - 1),
            "full_minus_approx_mW_per_pixel": actual - approx, "solver_wall_s": row.get("solver_wall_s"),
        }
    flat = list(map(flatten, rows))
    with (output / "summary.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(flat)


def timed_out(_signal, _frame):
    raise TimeoutError("Phase 4D optimization hit the 300-second wall deadline")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "results")
    parser.add_argument("--render-existing", action="store_true",
                        help="Render verified saved solver outputs without running optimization")
    args = parser.parse_args()
    output = args.output
    if not args.render_existing and output.exists() and any(output.iterdir()):
        parser.error("Use an empty output directory")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSER_CACHE))
    with sync_playwright() as playwright:
        browser, browser_info = browser_session(playwright)
        if args.render_existing:
            receipt = json.loads((output / "receipt.json").read_text())
            if receipt["browser"] != browser_info:
                raise ValueError("Browser configuration differs from preparation")
            originals = json.loads((output / "original_observations.json").read_text())
            solves = {cid: json.loads((output / "solves" / f"{cid}.json").read_text())
                      for cid in receipt["completed_instances"]}
            rows = final_renders(output, browser, originals, solves)
        else:
            rows = run_experiment(output, browser, browser_info)
        browser.close()
    write_results(output, rows)
    from .figures import make_figures
    make_figures(output)


def run_experiment(output, browser, browser_info):
    originals = prepare(output, browser)
    optimization_start = perf_counter()
    deadline = optimization_start + WALL_LIMIT
    solves = {}
    signal.signal(signal.SIGALRM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, WALL_LIMIT)
    try:
        for k in (8, 16):
            for name in design.INTERFACES:
                solves[f"{name}-{k}"] = optimize(output, name, k, deadline)
    except TimeoutError as error:
        print(str(error), flush=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    elapsed = perf_counter() - optimization_start
    receipt = {"browser": browser_info, "python": platform.python_version(), "scipy": version("scipy"),
               "optimization_wall_limit_s": WALL_LIMIT, "optimization_wall_s": elapsed,
               "design_sha256": sha256((HERE / "DESIGN.md").read_bytes()).hexdigest(),
               "annotations_sha256": sha256((HERE / "design.py").read_bytes()).hexdigest(),
               "source_inventory_sha256": sha256((render.SOURCES / "inventory.json").read_bytes()).hexdigest(),
               "completed_instances": list(solves)}
    save(output / "receipt.json", receipt)
    if len(solves) < 4:
        # Render finished instances, leaving any in-flight solve JSON as a diagnostic.
        for k in (8, 16):
            for name in design.INTERFACES:
                cid = f"{name}-{k}"
                solves.setdefault(cid, {"representatives": {}})
    return final_renders(output, browser, originals, solves)


if __name__ == "__main__":
    main()
