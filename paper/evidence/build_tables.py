"""Build paper tables and audit accepted evidence without rerunning experiments."""

from collections import Counter
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
A, B, C = (ROOT / "data/derived" / phase for phase in ("phase1a", "phase1b", "phase1c"))
P, S = (ROOT / "results/generated" / phase for phase in ("phase2a", "phase2b"))
THEMES = ("flatly", "darkly", "lux")


def csv_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tex(value):
    escaped = str(value).replace("&", r"\&").replace("_", r"\_").replace("%", r"\%").replace("#", r"\#")
    return escaped.replace("Delta E00", r"\(\Delta E_{00}\)")


def emit(name, caption, labels, rows, precision=None, *, wide=True):
    precision = precision or {}
    directory = OUT / "tables"
    directory.mkdir(exist_ok=True)
    with (directory / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(labels)
        writer.writerows(rows)
    env = "table*" if wide else "table"
    lines = [
        "% Requires booktabs. Place inside an IEEEtran document.",
        rf"\begin{{{env}}}[t]", r"\centering", r"\small",
        rf"\caption{{{tex(caption)}}}", rf"\label{{tab:{name}}}",
        r"\begin{tabular}{@" + "{}l" + "r" * (len(labels) - 1) + r"@{}}",
        r"\toprule", " & ".join(map(tex, labels)) + r" \\", r"\midrule",
    ]
    for row in rows:
        fields = [f"{value:.{precision[i]}f}" if i in precision else tex(value) for i, value in enumerate(row)]
        lines.append(" & ".join(fields) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", rf"\end{{{env}}}"]
    (directory / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def f2(point):
    return point["normal_vision_weighted_fidelity_delta_e2000"]


def f1(point):
    return point["worst_separation"]["delta_e2000"]


def check(audit, name, condition):
    audit.append({"check": name, "status": "pass" if condition else "discrepancy"})


def main():
    a = read(A / "provenance.json")
    b = read(B / "original_metrics.json")
    c = read(C / "instances.json")["instances"]
    p = read(P / "analysis.json")
    s = read(S / "sensitivity.json")
    d = read(S / "threshold_diagnostics.json")
    audit = []
    files = sorted(path for parent in (A, B, C, P, S, ROOT / "figures/generated/phase2a", ROOT / "figures/generated/phase2b")
                   for path in parent.rglob("*") if path.is_file())
    (OUT / "accepted_inputs.sha256").write_text("".join(f"{digest(path)}  {path.relative_to(ROOT)}\n" for path in files))
    for source in (A / "provenance.json", B / "provenance.json", C / "provenance.json", P / "provenance.json", S / "sensitivity.json"):
        record = read(source)
        for key in ("files_sha256", "inputs", "code", "analysis_code"):
            for rel, expected in record.get(key, {}).items():
                path = ROOT / rel
                check(audit, f"{source.parent.name} provenance hash {rel}", path.is_file() and digest(path) == expected)

    role_rows, area_rows = csv_rows(A / "color_roles.csv"), csv_rows(A / "pixel_areas.csv")
    case_by_theme = {row["theme"]: row for row in c if row["candidate_count"] == 16}
    datasets, originals, endpoints, fronts, runtimes, sensitivity, comparison, diagnosed, tritan = ([] for _ in range(9))
    for item in [a["source"]["license_file"], *a["source"]["themes"].values()]:
        path = ROOT / "data/raw" / f"bootswatch-{a['source']['version']}" / item["local_path"]
        check(audit, f"official Bootswatch file {item['local_path']}", path.is_file() and digest(path) == item["sha256"])
    for theme in THEMES:
        roles = [row for row in role_rows if row["theme"] == theme]
        areas = [row for row in area_rows if row["theme"] == theme]
        counts = {row["role"]: int(row["pixels"]) for row in areas}
        role_pixels = sum(count for name, count in counts.items() if name not in ("blended", "unmapped"))
        graph = read(C / "graphs" / f"{theme}.json")
        check(audit, f"{theme} Phase 1A pixel totals and graph coverage",
              sum(counts.values()) == graph["viewport_pixels"] == 518400 and
              all(counts[node["role"]] == node["solid_pixels"] for node in graph["nodes"]) and
              {row["role"]: row["hex"] for row in roles} == {node["role"]: node["original_srgb_hex"] for node in graph["nodes"]} and
              all(math.isclose(float(row["fraction_of_viewport"]), counts[row["role"]] / 518400, abs_tol=1e-15) for row in areas))
        for item in a["themes"][theme]["images"].values():
            check(audit, f"Phase 1A raster {item['path']}", digest(A / item["path"]) == item["sha256"])
        datasets.append((theme.title(), graph["bootstrap_color_mode"], len(roles), len(graph["separation_edges"]),
                         len(graph["contrast_contexts"]), role_pixels, counts["blended"], counts["unmapped"]))
        original, prior = case_by_theme[theme]["original"], b[theme]
        mins = original["minimum_delta_e2000_by_scenario"]
        check(audit, f"{theme} original sRGB, shared CVD scenarios and contrast",
              original["failed_contrast_contexts"] == prior["failed_contrast_contexts"] and
              all(abs(mins[key] - prior["minimum_delta_e2000_by_scenario"][key]) < 1e-12
                  for key in ("normal", "protanopia", "deuteranopia")) and
              abs(original["sensitivity_only_minimum_delta_e2000"] - prior["minimum_delta_e2000_by_scenario"]["tritanopia"]) < 1e-12)
        originals.append((theme.title(), mins["normal"], mins["protanopia"], mins["deuteranopia"], mins["tritanopia"],
                          original["sensitivity_only_minimum_delta_e2000"], f1(original), original["failed_contrast_contexts"]))
        trio = p["selected_16_candidate_palettes"][theme]
        comparison.append((theme.title(), f1(trio["original"]), f1(trio["balanced"]), f2(trio["balanced"]),
                           trio["original"]["failed_contrast_contexts"], trio["balanced"]["failed_contrast_contexts"]))

    candidates = csv_rows(C / "candidates.csv")
    sizes = Counter((row["theme"], int(row["candidate_count"]), row["role"]) for row in candidates)
    check(audit, "candidate domains equal the requested 8 and 16 nested sizes",
          len(candidates) == 792 and len(sizes) == 66 and all(size == key[1] for key, size in sizes.items()))
    for table in ("candidates.csv", "fidelity.csv", "contrast_incompatibilities.csv"):
        check(audit, f"{table} identical across the Phase 1C vision correction", digest(B / table) == digest(C / table))
    for directory, name, expected in ((B, "pairwise_distances.csv", 42240), (C, "pairwise_distances.csv", 42240),
                                       (C, "sensitivity_distances.csv", 10560)):
        check(audit, f"{directory.name}/{name} row count", len(csv_rows(directory / name)) == expected)

    runs = {(row["instance"], row["budget_index"], row["method"]): row for row in p["runs"]}
    for filename, source in (("solver_runs.csv", p["runs"]), ("sampled_front.csv", p["sampled_front"]),
                             ("encoded_front.csv", p["encoded_front"])):
        observed = csv_rows(P / filename)
        check(audit, f"Phase 2A {filename} matches JSON",
              len(observed) == len(source) and all(
                  (record["instance"], int(record["budget_index"]), record["method"], record["encoded_certified"]) ==
                  (row["instance"], row["budget_index"], row["method"], str(row["encoded_certified"])) and
                  float(record["weighted_fidelity_delta_e2000"]) == f2(row["palette"]) and
                  float(record["separation_delta_e2000"]) == f1(row["palette"])
                  for record, row in zip(observed, source)))
    check(audit, "Phase 2A paired runs share budgets and requested limits",
          len(runs) == 144 and all(
              (row["budget_encoded"], row["time_limit_s"]) ==
              (runs[key[:2] + ("marginal",)]["budget_encoded"], runs[key[:2] + ("marginal",)]["time_limit_s"])
              for key, row in runs.items() if key[2] == "threshold"))
    optimized_points = [r["palette"] for r in p["runs"]]
    check(audit, "Phase 2A stored full-precision hard checks and budget", all(
        row["palette"]["encoded_fidelity"] <= row["budget_encoded"] and
        not row["palette"]["encoded_conflicts_violated"] and not row["palette"]["failed_contrast_contexts"] and
        not row["palette"]["status_pairs_below_floor"] for row in p["runs"]))
    check(audit, "Phase 2A certification totals",
          Counter(row["method"] for row in p["runs"] if row["encoded_certified"]) == {"threshold": 66, "marginal": 48} and
          len(p["budget_winners"]) == 72 and all(row["encoded_certified"] for row in p["budget_winners"]))

    for record in c:
        cid = record["id"]
        subset = [row for row in p["sampled_front"] if row["instance"] == cid]
        low, high = subset[0]["palette"], subset[-1]["palette"]
        left, right = record["optimized"]["minimum_fidelity"], record["optimized"]["maximum_separation"]
        check(audit, f"{cid} sampled endpoints agree in objective values with Phase 1C",
              all(abs(x-y) < 1e-12 for x, y in ((f2(low), f2(left)), (f1(low), f1(left)), (f1(high), f1(right)), (f2(high), f2(right)))))
        check(audit, f"{cid} phase 2A front strictly increases in both coordinates",
              all(f1(x["palette"]) < f1(y["palette"]) and f2(x["palette"]) < f2(y["palette"]) for x, y in zip(subset, subset[1:])))
        label = f"{record['theme'].title()} / {record['candidate_count']}"
        endpoints.append((label, f1(record["original"]), f1(low), f2(low), f1(high), f2(high)))
        fronts.append((label, len({key[1] for key in runs if key[0] == cid}), len(subset),
                       sum(row["encoded_certified"] for row in subset), f1(low), f1(high)))
        groups = [[row for key, row in runs.items() if key[0] == cid and key[2] == method] for method in ("threshold", "marginal")]
        runtimes.append((label, len(groups[0]), *(v for group in groups for v in
                         (sum(row["encoded_certified"] for row in group), median(row["runtime_s"] for row in group)))))
    runtime_groups = [[row for row in runs.values() if row["method"] == method] for method in ("threshold", "marginal")]
    runtimes.append(("All instances", len(runtime_groups[0]), *(v for group in runtime_groups for v in
                     (sum(row["encoded_certified"] for row in group), median(row["runtime_s"] for row in group)))))

    render = read(P / "render_validation.json")
    for row in render["renders"]:
        check(audit, f"Phase 2A raster and contrast {row['file']}",
              digest(P / row["file"]) == row["sha256"] and
              (not row["failed_contexts"] if row["palette"] != "original" else
               row["sha256"] == a["themes"][row["theme"]]["images"]["dashboard"]["sha256"]))

    cases = {(row["instance"], row["variant"]): row for row in s["cases"]}
    sensitivity_csv = csv_rows(S / "sensitivity.csv")
    check(audit, "Phase 2B sensitivity CSV matches JSON and reports zero active violations",
          len(sensitivity_csv) == 90 and len(cases) == 30 and all(
              (winner := cases[row["instance"], row["variant"]]["points"][row["point"]]["winner"])["encoded_certified"] and
              row["encoded_certified"] == "True" and cases[row["instance"], row["variant"]]["feasibility"] == "FEASIBLE" and
              not winner["palette"]["active_critical_violations"] and not winner["palette"]["failed_contrast_contexts"] and
              float(row["equal_fidelity_delta_e2000"]) == winner["palette"]["equal_fidelity_delta_e2000"] and
              float(row["separation_delta_e2000"]) == f1(winner["palette"])
              for row in sensitivity_csv))
    for record in c:
        cid = record["id"]
        minimum = [cases[cid, variant]["points"]["minimum_deviation"]["winner"]["palette"]
                   for variant in ("floor_3", "baseline", "floor_10", "pixel_weights")]
        sensitivity.append((f"{record['theme'].title()} / {record['candidate_count']}",
                            *(f2(palette) for palette in minimum[:3]),
                            minimum[1]["area_fidelity_delta_e2000"], minimum[3]["area_fidelity_delta_e2000"]))
        midpoint, maximum = (
            [cases[cid, variant]["points"][point]["winner"]["palette"]["brettel_separation_delta_e2000"]
             for variant in ("baseline", "machado_proxy")]
            for point in ("relative_midpoint", "maximum_separation")
        )
        tritan.append((f"{record['theme'].title()} / {record['candidate_count']}", *midpoint, *maximum))
    for row in d["cases"]:
        on, off = row["presolve_on"], row["presolve_off"]
        pa = runs[row["instance"], row["budget_index"], "threshold"]
        missing = [role for role, value in on["vector_audit"]["role_sums"].items() if value == 0]
        check(audit, f"diagnostic matches accepted Phase 2A failure {row['instance']} budget {row['budget_index']}",
              row["budget_encoded"] == pa["budget_encoded"] and on["scipy_status"] == 0 and off["scipy_status"] == 2 and
              row["accepted_marginal"]["proves_target_infeasible"] and row["full_budget_presolve_off"]["matches_accepted_marginal_objectives"] and
              on["vector_audit"]["max_row_violation"] == 1)
        diagnosed.append((row["instance"], row["budget_index"], row["budget_encoded"], row["threshold_rank"],
                          ", ".join(missing), on["scipy_status"], off["scipy_status"], row["full_budget_presolve_off"]["rank"]))
    check(audit, "recorded diagnostics refer to the accepted Phase 2A archive",
          len(d["cases"]) == 6 and d["phase2a_analysis_sha256"] == digest(P / "analysis.json"))

    emit("dataset", "Bootswatch 5.3.8 dashboard and semantic graphs. Each 960 by 540 render generated 8- and 16-candidate instances.",
         ("Theme", "Mode", "Roles", "Sep. edges", "WCAG contexts", "Solid pixels", "Blended", "Unmapped"), datasets)
    emit("originals", "Original-palette minimum separations (Delta E00) across graph edges. The last column is the number of failed WCAG contexts out of eight.",
         ("Theme", "Normal", "Protan", "Deutan", "Brettel tritan", "Machado proxy", "Overall min.", "WCAG fails"), originals,
         dict.fromkeys(range(1, 7), 2))
    emit("endpoints", "Original and optimized endpoints. Separation and weighted deviation are reported in Delta E00.",
         ("Theme / size", "Original sep.", "Min.-dev. sep.", "Min. dev.", "Max. sep.", "Dev. at max."), endpoints,
         dict.fromkeys(range(1, 6), 2))
    emit("pareto", "Sampled bi-objective points. Certification applies to the encoded objectives. Separation is in Delta E00.",
         ("Theme / size", "Caps", "Retained", "Certified", "Min. sep.", "Max. sep."), fronts, {4: 2, 5: 2})
    emit("runtime", "Paired epsilon-constraint calls with a common requested three-second limit. Runtime is the median of all attempts in seconds.",
         ("Theme / size", "Paired caps", "Threshold cert.", "Threshold (s)", "Marginal cert.", "Marginal (s)"), runtimes, {3: 3, 5: 3})
    emit("sensitivity", "Minimum-deviation endpoints under critical floors of 3, 5, and 10 Delta E00. The final two columns score both weighting policies on the same area scale.",
         ("Theme / size", "Floor 3", "Floor 5", "Floor 10", "Equal opt., area score", "Area opt., area score"), sensitivity,
         dict.fromkeys(range(1, 6), 3))
    emit("tritan_sensitivity", "Robust separation scored under the primary Brettel scenarios (Delta E00). Columns compare the model used to optimize each configuration-relative midpoint and maximum-separation endpoint.",
         ("Theme / size", "Midpoint Brettel", "Midpoint proxy", "Max. Brettel", "Max. proxy"), tritan,
         dict.fromkeys(range(1, 5), 3))
    emit("balanced_renders", "Accepted original and balanced dashboard comparisons using the 16-candidate instances.",
         ("Theme", "Original sep.", "Balanced sep.", "Balanced dev.", "Original WCAG fails", "Balanced WCAG fails"), comparison,
         {1: 2, 2: 2, 3: 2})
    emit("threshold_diagnostics", "Presolve-dependent threshold failures. Budget indices are zero-based, status codes are from SciPy, and the last column is the certified full-budget recovery.",
         ("Instance", "Index", "Encoded cap", "Failed rank", "Omitted roles", "On", "Off", "Recovered rank"), diagnosed)

    replay_audit = read(C / "dashboard_audit.json")
    from colour.difference import delta_E_CIE2000
    import numpy as np

    sharma = read(ROOT / "data/phase1b-sources.json")["sharma_2005"]
    sharma_path = ROOT / sharma["local_path"]
    reference = np.loadtxt(sharma_path)
    sharma_error = float(np.max(np.abs(delta_E_CIE2000(reference[:, :3], reference[:, 3:6]) - reference[:, 6])))
    check(audit, "Sharma data checksum, case count, and published rounding tolerance",
          digest(sharma_path) == sharma["sha256"] and reference.shape == (34, 7) and sharma_error <= 5e-5)
    result = {
        "scope": "checks on accepted artifacts and reported values, no new experiment solves",
        "accepted_output_files": len(files), "checks": audit,
        "discrepancies": [row["check"] for row in audit if row["status"] != "pass"],
        "phase2a_max_observed_fidelity_encoding_error": max(abs(palette["encoded_fidelity"] / 1e6 - f2(palette)) for palette in optimized_points),
        "sharma_max_absolute_delta_e2000_error": sharma_error,
        "phase2b_epsilon_attempt_runtime_s": sum(attempt["runtime_s"] for case in s["cases"]
                                                for point in case["points"].values() for attempt in point["attempts"]),
        "phase1c_rgb_only_ambiguous_solid_pixels": {theme: values["solid_pixels_ambiguous_under_rgb_only"]
                                                  for theme, values in replay_audit["themes"].items()},
    }
    (OUT / "audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{len(audit)} audit checks, {len(result['discrepancies'])} flagged; {len(files)} accepted files indexed")


if __name__ == "__main__":
    main()
