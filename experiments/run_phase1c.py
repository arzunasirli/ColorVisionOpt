"""Regenerate the real instances and exercise the existing solver with power disabled."""

import argparse
from collections import defaultdict
import csv
from importlib.metadata import version
import json
from pathlib import Path

import numpy as np

from colorvisionopt.brettel import brettel_tritan_srgb
from colorvisionopt.color_metrics import delta_e_2000, gamut_statistics, hex_to_srgb, simulate_srgb, srgb_to_lab
from experiments.build_phase1b import (
    CANDIDATE_COUNTS, ROLE_INDEX, ROLES, ROOT, THEMES, candidate_tables, hash_file, original_metrics, write_json,
)
from solver_prototype import milp_prototype as solver


INPUT = ROOT / "data/derived/phase1b"
OUTPUT = ROOT / "data/derived/phase1c"
PRIMARY = ("normal", "protanopia", "deuteranopia", "tritanopia")
SENSITIVITY = "machado_tritan_proxy"
FIDELITY_SCALE = 1_000_000
DALTONLENS_REV = "1a01fc1bf8d8dd419af8343b80b05e98ba50a75d"


def corrected_labs(rgb):
    raw = {name: simulate_srgb(rgb, name, clip=False) for name in PRIMARY[:-1]}
    raw["tritanopia"] = brettel_tritan_srgb(rgb, clip=False)
    raw[SENSITIVITY] = simulate_srgb(rgb, "tritanopia", clip=False)
    return {name: srgb_to_lab(np.clip(values, 0, 1)) for name, values in raw.items()}, raw


def load_palettes():
    palettes = defaultdict(dict)
    with (INPUT / "candidates.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["theme"], int(row["candidate_count"]), row["role"])
            if row["candidate_id"] in palettes[key]:
                raise ValueError(f"Duplicate candidate: {row}")
            palettes[key][row["candidate_id"]] = row["srgb_hex"]
    return palettes


def conflict(left, right, a, b):
    return tuple(sorted(((left, a), (right, b))))


def solver_contract(count, graph, tables):
    _, fidelity, distances, contrast_rows = tables
    ids = [f"c{i:02d}" for i in range(count)]
    indices = {key: i for i, key in enumerate(ids)}
    edges = graph["separation_edges"]
    contexts = {context["id"]: context for context in graph["contrast_contexts"]}
    contrast_conflicts = {
        conflict(contexts[context]["foreground"], contexts[context]["background"], a, b)
        for _, _, context, a, b, _, _ in contrast_rows
    }
    worst = {edge["id"]: np.full((count, count), np.inf) for edge in edges}
    for _, _, edge, scenario, a, b, distance in distances:
        if scenario in PRIMARY:
            i, j = indices[a], indices[b]
            worst[edge][i, j] = min(worst[edge][i, j], distance)
    if not all(np.isfinite(table).all() for table in worst.values()):
        raise ValueError("Missing primary separation values")

    floor_conflicts = set()
    normalized = []
    for edge in edges:
        table = worst[edge["id"]]
        normalized.append(table / edge["normalization_delta_e"])
        floor = edge["critical_floor_delta_e"]
        if floor is not None:
            for i, j in np.argwhere(table < floor):
                floor_conflicts.add(conflict(edge["left"], edge["right"], ids[i], ids[j]))
    levels = np.unique(normalized)
    costs = {role: {} for role in ROLES}
    for _, _, role, candidate, _, _, weighted in fidelity:
        costs[role][candidate] = round(weighted * FIDELITY_SCALE)
    ranked_edges = []
    for edge, table in zip(edges, normalized, strict=True):
        ranks = np.searchsorted(levels, table)
        ranked_edges.append({
            "roles": [edge["left"], edge["right"]],
            "separation": {a: dict(zip(ids, map(int, ranks[i]), strict=True)) for i, a in enumerate(ids)},
        })
    contract = {
        "description": "Phase 1C two-objective diagnostic. Power disabled. Separation is an exact order rank.",
        "roles": {role: ids for role in ROLES},
        "fidelity": costs,
        "power": {role: dict.fromkeys(ids, 0) for role in ROLES},
        "edges": ranked_edges,
    }
    return contract, levels, {"wcag": contrast_conflicts, "critical_separation": floor_conflicts}


def json_conflicts(conflicts):
    return [list(map(list, row)) for row in sorted(conflicts)]


def solve_instance(contract, levels, families, time_limit):
    def instance(conflicts):
        return solver.parse_instance({**contract, "conflicts": json_conflicts(conflicts)})

    combined = set().union(*families.values())
    inst = instance(combined)
    fidelity = solver.minimize_cost(inst, 1, 0, time_limit=time_limit)
    status = "FEASIBLE" if fidelity.assignment is not None else fidelity.status
    proof = {
        "combined_feasibility": status, "solver_status": fidelity.status,
        "incompatibilities_by_family": {name: len(rows) for name, rows in families.items()},
        "combined_unique_incompatibilities": len(combined),
    }
    if status == solver.INFEASIBLE:
        probes = {"domains_only": set(), **families}
        proof["diagnostic_subsets"] = {
            name: solver.minimize_cost(instance(rows), 1, 0, time_limit=time_limit).status
            for name, rows in probes.items()
        }
    if fidelity.assignment is None:
        return proof, {}, combined

    separation = solver.maximize_separation_threshold(inst, time_limit=time_limit)
    points = {"minimum_fidelity": fidelity}
    proof["maximum_separation_search"] = {
        "status": separation.status,
        "lower_normalized": float(levels[separation.incumbent]) if separation.incumbent is not None else None,
        "upper_normalized": float(levels[separation.bound]) if separation.bound is not None else None,
    }
    if separation.assignment is not None:
        tie_break = solver.minimize_cost(inst, 1, 0, min_f1=separation.incumbent, time_limit=time_limit)
        points["maximum_separation"] = tie_break if tie_break.assignment is not None else separation
        proof["maximum_separation_fidelity_tie_break"] = tie_break.status
    return proof, points, combined


def palette_metrics(graph, palette, rgb, lab, selection):
    columns = [int(candidate[1:]) for candidate in selection]
    indices = np.arange(len(ROLES)), columns
    edges, contexts = graph["separation_edges"], graph["contrast_contexts"]
    selected = {scenario: lab[scenario][indices][:, None, :] for scenario in PRIMARY}
    result = original_metrics(rgb[indices][:, None, :], selected, edges, contexts)
    errors = delta_e_2000(lab["normal"][indices], lab["normal"][:, 0])
    result["normal_vision_weighted_fidelity_delta_e2000"] = float(sum(
        errors[ROLE_INDEX[node["role"]]] * node["fidelity_weight"] for node in graph["nodes"]
    ))
    result["assignment"] = {role: palette[role][columns[i]] for i, role in enumerate(ROLES)}
    result["candidate_ids"] = dict(zip(ROLES, selection, strict=True))
    proxy = lab[SENSITIVITY][indices]
    result["sensitivity_only_minimum_delta_e2000"] = min(
        float(delta_e_2000(proxy[ROLE_INDEX[edge["left"]]], proxy[ROLE_INDEX[edge["right"]]])) for edge in edges
    )
    return result


def write_table(output, name, header, rows):
    with (output / name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def build(output, time_limit):
    protected = (INPUT, INPUT.parent / "phase1a", *(ROOT / name for name in ("solver_prototype", "verification", "oled_model")))
    if any(output.resolve().is_relative_to(path) or path.is_relative_to(output.resolve()) for path in protected):
        raise ValueError("Use a separate Phase 1C output directory")
    if time_limit <= 0:
        raise ValueError("Provide a positive time limit per solver call")
    accepted = load_palettes()
    graphs, records, clipping, distances, solver_inputs = {}, [], [], [], {}
    tables = {
        "candidates.csv": (("theme", "candidate_count", "role", "candidate_id", "srgb_hex", "is_original", "policy"), []),
        "fidelity.csv": (("theme", "candidate_count", "role", "candidate_id", "delta_e2000", "role_weight", "weighted_delta_e2000"), []),
        "contrast_incompatibilities.csv": (("theme", "candidate_count", "context_id", "foreground_candidate", "background_candidate", "ratio", "minimum_ratio"), []),
    }
    for theme in THEMES:
        graph = json.loads((INPUT / "graphs" / f"{theme}.json").read_text())
        graphs[theme] = graph
        originals = {node["role"]: node["original_srgb_hex"] for node in graph["nodes"]}
        palette = {}
        for role in ROLES:
            large = accepted[theme, 16, role]
            small = accepted[theme, 8, role]
            palette[role] = [large[f"c{i:02d}"] for i in range(16)]
            if palette[role][0] != originals[role] or list(small.values()) != palette[role][:8]:
                raise ValueError(f"Accepted palette mismatch for {theme} {role}")
        rgb = np.array([[hex_to_srgb(color) for color in palette[role]] for role in ROLES])
        lab, raw = corrected_labs(rgb)
        for count in (1, *CANDIDATE_COUNTS):
            for scenario, values in raw.items():
                clipping.append({"theme": theme, "colors_per_role": count, "scenario": scenario,
                                 **gamut_statistics(values[:, :count])})
        baseline = palette_metrics(graph, palette, rgb, lab, ["c00"] * len(ROLES))
        for count in CANDIDATE_COUNTS:
            rows = candidate_tables(theme, count, palette, lab, rgb, graph["separation_edges"], graph["contrast_contexts"])
            for (_, table), data in zip(tables.values(), (rows[0], rows[1], rows[3]), strict=True):
                table.extend(data)
            distances.extend(rows[2])
            contract, levels, families = solver_contract(count, graph, rows)
            proof, points, combined = solve_instance(contract, levels, families, time_limit)
            identifier = f"{theme}-{count}"
            solver_inputs[identifier] = {**contract, "conflicts": json_conflicts(combined)}
            optimized = {}
            for label, point in points.items():
                evaluated = palette_metrics(graph, palette, rgb, lab, point.assignment)
                if evaluated["failed_contrast_contexts"] or evaluated["status_pairs_below_floor"]:
                    raise ValueError(f"Solver assignment violates full-precision constraints: {identifier}")
                optimized[label] = {"solver_status": point.status, **evaluated}
            records.append({"id": identifier, "theme": theme, "candidate_count": count,
                            "solver_input": f"solver_inputs/{identifier}.json", "graph": f"graphs/{theme}.json",
                            "feasibility": proof, "original": baseline, "optimized": optimized})
            print(identifier, proof["combined_feasibility"], flush=True)

    (output / "graphs").mkdir(parents=True, exist_ok=True)
    (output / "solver_inputs").mkdir(exist_ok=True)
    for theme, graph in graphs.items():
        write_json(output / "graphs" / f"{theme}.json", graph)
    for identifier, data in solver_inputs.items():
        write_json(output / "solver_inputs" / f"{identifier}.json", data)
    for name, (header, rows) in tables.items():
        write_table(output, name, header, rows)
    header = ("theme", "candidate_count", "edge_id", "scenario", "left_candidate", "right_candidate", "delta_e2000")
    write_table(output, "pairwise_distances.csv", header, (row for row in distances if row[3] in PRIMARY))
    write_table(output, "sensitivity_distances.csv", header, (row for row in distances if row[3] == SENSITIVITY))
    write_json(output / "gamut_clipping.json", clipping)
    write_json(output / "instances.json", {
        "primary_scenarios": PRIMARY, "sensitivity_only": SENSITIVITY, "power": "disabled_zero_placeholder",
        "fidelity_scale": FIDELITY_SCALE, "separation_encoding": "ordinal ranks over distinct full-precision normalized values",
        "time_limit_seconds_per_call": time_limit, "instances": records,
    })
    source_files = (
        "vendor/libDaltonLens/libDaltonLens.c", "vendor/libDaltonLens/libDaltonLens.h", "vendor/libDaltonLens/LICENSE",
        "src/colorvisionopt/brettel.py", "src/colorvisionopt/brettel_adapter.c", "experiments/run_phase1c.py",
        "solver_prototype/milp_prototype.py", "verification/enumeration_oracle.py",
        "data/derived/phase1b/candidates.csv", "data/derived/phase1b/provenance.json",
        *(f"data/derived/phase1b/graphs/{theme}.json" for theme in THEMES),
    )
    write_json(output / "provenance.json", {
        "brettel_paper": "https://doi.org/10.1364/JOSAA.14.002647", "daltonlens_revision": DALTONLENS_REV,
        "daltonlens_url": f"https://github.com/DaltonLens/libDaltonLens/tree/{DALTONLENS_REV}", "license": "Unlicense",
        "daltonlens_method": "two half-plane projection, Smith–Pokorny LMS, sRGB white neutral, severity 1",
        "encoding": "normalized sRGB decoded to linear, projected as float, clipped to display gamut before CIELAB",
        "machado_severity": 100, "scipy": version("scipy"),
        "files_sha256": {path: hash_file(ROOT / path) for path in source_files},
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--time-limit", type=float, default=20)
    options = parser.parse_args()
    build(options.output, options.time_limit)
