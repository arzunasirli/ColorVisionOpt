"""Build color metrics and graph instance tables from the accepted Phase 1A export."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np

from colorvisionopt.color_metrics import (
    CVD_SEVERITY, GAMUT_TOLERANCE, SCENARIOS, contrast_ratio, delta_e_2000,
    gamut_statistics, hex_to_srgb, rgb8_to_srgb, simulate_srgb, srgb_to_lab,
)
from colorvisionopt.dashboard_graph import (
    ANCHORS, CANDIDATE_COUNTS, FIXTURE_SHA256, ROLES, candidate_colors,
    candidate_policy, contrast_contexts, separation_edges,
)


ROOT = Path(__file__).resolve().parents[1]
PHASE1A = ROOT / "data/derived/phase1a"
DEFAULT_OUTPUT = ROOT / "data/derived/phase1b"
THEMES = ("flatly", "darkly", "lux")
ROLE_INDEX = {role: index for index, role in enumerate(ROLES)}
ROLE_WEIGHT = 1 / len(ROLES)


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def read_inputs():
    fixture_hash = hash_file(ROOT / "experiments/dashboard.html")
    provenance = json.loads((PHASE1A / "provenance.json").read_text())
    if fixture_hash != FIXTURE_SHA256 or provenance["fixture"]["sha256"] != fixture_hash:
        raise ValueError("The graph mapping requires the audited Phase 1A dashboard fixture")
    palettes, pixels = defaultdict(dict), defaultdict(dict)
    with (PHASE1A / "color_roles.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            palette = palettes[row["theme"]]
            rgb = rgb8_to_srgb([int(row[channel]) for channel in "rgb"])
            if row["role"] in palette or not np.array_equal(rgb, hex_to_srgb(row["hex"])):
                raise ValueError(f"Duplicate or inconsistent Phase 1A color row: {row}")
            palette[row["role"]] = row["hex"].lower()
    with (PHASE1A / "pixel_areas.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            occupancy = pixels[row["theme"]]
            count = int(row["pixels"])
            if row["role"] in occupancy or count < 0:
                raise ValueError(f"Duplicate or invalid Phase 1A pixel row: {row}")
            occupancy[row["role"]] = count
    if set(palettes) != set(THEMES) or set(pixels) != set(THEMES):
        raise ValueError("Expected the three accepted Phase 1A themes")
    viewport = provenance["browser"]["context"]["viewport"]
    total_pixels = viewport["width"] * viewport["height"]
    for theme in THEMES:
        if set(palettes[theme]) != set(ROLES) or set(pixels[theme]) != set(ROLES) | {"blended", "unmapped"}:
            raise ValueError(f"Role coverage mismatch for {theme}")
        if sum(pixels[theme].values()) != total_pixels:
            raise ValueError(f"Pixel counts do not match the viewport for {theme}")
    return palettes, pixels, total_pixels, provenance


def role_lab(rgb):
    raw = {scenario: simulate_srgb(rgb, scenario, clip=False) for scenario in SCENARIOS}
    lab = {scenario: srgb_to_lab(np.clip(values, 0, 1)) for scenario, values in raw.items()}
    return lab, raw


def original_metrics(rgb, lab, edges, contexts):
    distances = []
    for edge in edges:
        left, right = (ROLE_INDEX[edge[key]] for key in ("left", "right"))
        for scenario, values in lab.items():
            delta = float(delta_e_2000(values[left, 0], values[right, 0]))
            floor = edge["critical_floor_delta_e"]
            distances.append({
                "edge_id": edge["id"], "scenario": scenario, "delta_e2000": delta,
                "normalized_delta_e": delta / edge["normalization_delta_e"],
                "critical_floor_delta_e": floor,
                "below_critical_floor": floor is not None and delta < floor,
            })
    contrasts = []
    for context in contexts:
        foreground, background = (ROLE_INDEX[context[key]] for key in ("foreground", "background"))
        ratio = float(contrast_ratio(rgb[foreground, 0], rgb[background, 0]))
        minimum = context["minimum_ratio"]
        contrasts.append({
            "context_id": context["id"], "ratio": ratio, "minimum_ratio": minimum,
            "margin": ratio - minimum, "passes": ratio >= minimum,
        })
    return {
        "minimum_delta_e2000_by_scenario": {
            scenario: min(row["delta_e2000"] for row in distances if row["scenario"] == scenario)
            for scenario in SCENARIOS
        },
        "worst_separation": min(distances, key=lambda row: row["normalized_delta_e"]),
        "normal_vision_weighted_fidelity_delta_e2000": 0.0,
        "failed_contrast_contexts": sum(not row["passes"] for row in contrasts),
        "status_pairs_below_floor": sorted({row["edge_id"] for row in distances if row["below_critical_floor"]}),
        "separation": distances, "contrast": contrasts,
    }


def candidate_tables(theme, count, palette, lab, rgb, edges, contexts):
    ids = [f"c{index:02d}" for index in range(count)]
    candidates, fidelity, pairwise, incompatible = [], [], [], []
    for role, role_index in ROLE_INDEX.items():
        normal = lab["normal"][role_index, :count]
        deviations = delta_e_2000(normal, normal[0])
        for index, candidate_id in enumerate(ids):
            key = (theme, count, role, candidate_id)
            candidates.append((*key, palette[role][index], int(index == 0), candidate_policy(role)))
            delta = float(deviations[index])
            fidelity.append((*key, delta, ROLE_WEIGHT, delta * ROLE_WEIGHT))

    for edge in edges:
        left, right = (ROLE_INDEX[edge[key]] for key in ("left", "right"))
        for scenario, values in lab.items():
            distances = delta_e_2000(values[left, :count, None], values[right, None, :count])
            for (i, j), delta in np.ndenumerate(distances):
                pairwise.append((theme, count, edge["id"], scenario, ids[i], ids[j], float(delta)))

    for context in contexts:
        foreground, background = (ROLE_INDEX[context[key]] for key in ("foreground", "background"))
        ratios = contrast_ratio(rgb[foreground, :count, None], rgb[background, None, :count])
        limit = context["minimum_ratio"]
        for i, j in np.argwhere(ratios < limit):
            incompatible.append((theme, count, context["id"], ids[i], ids[j], float(ratios[i, j]), limit))
    return candidates, fidelity, pairwise, incompatible


def write_json(path, contents):
    path.write_text(json.dumps(contents, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def build(output):
    if output.resolve().is_relative_to(PHASE1A):
        raise ValueError("Phase 1B outputs must use a separate directory from Phase 1A renders")
    palettes, pixels, total_pixels, phase1a = read_inputs()
    edges, contexts = separation_edges(), contrast_contexts()
    graphs, instances, originals, clipping = {}, [], {}, []
    tables = {
        "candidates.csv": (
            ("theme", "candidate_count", "role", "candidate_id", "srgb_hex", "is_original", "policy"), []),
        "fidelity.csv": (
            ("theme", "candidate_count", "role", "candidate_id", "delta_e2000", "role_weight", "weighted_delta_e2000"), []),
        "pairwise_distances.csv": (
            ("theme", "candidate_count", "edge_id", "scenario", "left_candidate", "right_candidate", "delta_e2000"), []),
        "contrast_incompatibilities.csv": (
            ("theme", "candidate_count", "context_id", "foreground_candidate", "background_candidate", "ratio", "minimum_ratio"), []),
    }
    for theme in THEMES:
        palette = {role: candidate_colors(role, palettes[theme][role], max(CANDIDATE_COUNTS)) for role in ROLES}
        rgb = np.array([[hex_to_srgb(color) for color in palette[role]] for role in ROLES])
        lab, raw = role_lab(rgb)
        originals[theme] = original_metrics(rgb, lab, edges, contexts)
        graphs[theme] = {
            "theme": theme, "bootstrap_color_mode": phase1a["themes"][theme]["bootstrap_color_mode"],
            "nodes": [
                {"role": role, "original_srgb_hex": palettes[theme][role],
                 "solid_pixels": pixels[theme][role], "viewport_fraction": pixels[theme][role] / total_pixels,
                 "fidelity_weight": ROLE_WEIGHT, "candidate_policy": candidate_policy(role)}
                for role in ROLES
            ],
            "separation_edges": edges, "contrast_contexts": contexts,
            "viewport_pixels": total_pixels, "blended_pixels": pixels[theme]["blended"],
            "unmapped_pixels": pixels[theme]["unmapped"],
        }
        for count in (1, *CANDIDATE_COUNTS):
            scope = "original" if count == 1 else "candidates"
            for scenario, values in raw.items():
                clipping.append({"theme": theme, "scope": scope, "colors_per_role": count,
                                 "scenario": scenario, **gamut_statistics(values[:, :count])})
        for count in CANDIDATE_COUNTS:
            rows = candidate_tables(theme, count, palette, lab, rgb, edges, contexts)
            for (_, table), data in zip(tables.values(), rows, strict=True):
                table.extend(data)
            instances.append({
                "id": f"{theme}-{count}", "theme": theme, "candidate_count": count,
                "graph": f"graphs/{theme}.json", "candidate_rows": len(rows[0]),
                "pairwise_distance_rows": len(rows[2]), "contrast_conflict_rows": len(rows[3]),
            })

    graph_dir = output / "graphs"
    graph_dir.mkdir(parents=True, exist_ok=True)
    for theme, graph in graphs.items():
        write_json(graph_dir / f"{theme}.json", graph)
    for filename, (header, rows) in tables.items():
        with (output / filename).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
    write_json(output / "original_metrics.json", originals)
    write_json(output / "gamut_clipping.json", clipping)
    write_json(output / "instances.json", {
        "schema_version": 1, "instances": instances, "table_files": list(tables),
        "partition_by": ["theme", "candidate_count"], "scenarios": list(SCENARIOS),
        "original_metrics": "original_metrics.json", "gamut_clipping": "gamut_clipping.json",
        "power_costs": {"status": "unavailable", "future_lookup_key": "srgb_hex",
                        "future_value": "power_cost_w_per_pixel", "lookup_scope": "one panel and operating condition"},
    })
    write_json(output / "provenance.json", {
        "sources": json.loads((ROOT / "data/phase1b-sources.json").read_text()),
        "inputs": {
            str(path.relative_to(ROOT)): hash_file(path)
            for path in (ROOT / "experiments/dashboard.html", ROOT / "data/bootswatch-5.3.8.json",
                         *(PHASE1A / filename for filename in ("color_roles.csv", "pixel_areas.csv", "provenance.json")))
        },
        "code": {
            path: hash_file(ROOT / path)
            for path in ("experiments/build_phase1b.py", "src/colorvisionopt/color_metrics.py",
                         "src/colorvisionopt/dashboard_graph.py", "requirements-phase1a.lock")
        },
        "runtime": {"python": platform.python_version(), "architecture": platform.machine(),
                    "packages": {name: version(name) for name in ("numpy", "colorspacious", "colour-science")}},
        "vision": {
            "scenarios_and_colorspacious_keys": SCENARIOS, "severity_for_cvd": CVD_SEVERITY,
            "transform": "encoded sRGB1+CVD to encoded sRGB1 via a linear-light Machado matrix",
            "tritanopia_interpretation": "severity-100 tritanomaly proxy",
            "clipping": "clip encoded channels to [0, 1] before CIELAB",
            "clipping_report_tolerance": GAMUT_TOLERANCE,
        },
        "metrics": {"lab_illuminant": "D65, CIE 1931 2 degree", "delta_e": "CIEDE2000, kL=kC=kH=1",
                    "contrast": "WCAG 2.2, opaque original sRGB, compared at full precision"},
        "experimental_parameters": {
            "candidate_lightness_percent_anchors": ANCHORS, "candidate_algorithm": "HSL lightness sweep at source hue and saturation, followed by byte rounding and stable deduplication",
            "normalization_delta_e": edges[0]["normalization_delta_e"],
            "status_floor_delta_e": edges[0]["critical_floor_delta_e"], "uniform_fidelity_weight": ROLE_WEIGHT,
        },
    })
    print(f"Wrote {len(instances)} instances for {len(graphs)} themes to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    build(parser.parse_args().output)
