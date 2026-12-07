"""Write triobjective/results/math5_summary.md from math5_results.json (standard library only).

    python3 -B triobjective/summarize_math5.py
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "results"


def vec(p):
    return (p["F1_rank"], p["F2_encoded"], p["F3_encoded"])


def run():
    doc = json.loads((OUT / "math5_results.json").read_text())
    meta = doc["meta"]
    lines = ["# Math 5 summary (generated)", "",
             f"**{meta['label']}.** Power is reported at brightness {meta['brightness']} in mW per pixel "
             "(area-weighted model with the blended term held at the original render). Nexus One screen values "
             "assume the render's color distribution fills the 480×800 screen. Not measured; no energy or battery claims.", "",
             f"Grid: {meta['grid']}; method {meta['grid_method']}; payoff cross-check {meta['payoff_cross_check_method']}; "
             f"time limit {meta['time_limit_seconds_per_call']} s per call; total runtime {meta['total_runtime_s']:.1f} s. "
             "Complete front not claimed.", "",
             f"Rounding bound {meta['rounding_bound_mW_per_pixel']:.2e} mW/pixel. {meta['resolution_note']}", ""]
    lines += ["## Solves", "", "| Instance | Cells | OPTIMAL | INFEASIBLE (proven) | Uncertified | Max cell time (s) | "
              "Front points (all certified?) | Instance runtime (s) |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in doc["instances"]:
        st = [c["status"] for c in r["cells"]]
        unc = [f"({c['eps2_index']},{c['eps3_index']}) {c['status']}" for c in r["cells"]
               if c["status"] not in ("OPTIMAL", "INFEASIBLE")]
        lines.append(f"| {r['id']} | {len(st)} | {st.count('OPTIMAL')} | {st.count('INFEASIBLE')} | "
                     f"{'; '.join(unc) or 'none'} | {max(c['runtime_s'] for c in r['cells']):.2f} | "
                     f"{len(r['front'])} ({all(p['certified'] for p in r['front'])}) | {r['runtime_s']:.1f} |")
    for r in doc["instances"]:
        o = r["original"]
        pi = r["power_inputs"]
        lines += ["", f"## {r['id']}", "",
                  f"Power coefficients (encoded): {pi['coefficient_range_encoded'][0]}–{pi['coefficient_range_encoded'][1]}; "
                  f"blended constant {pi['power_constant_encoded']} (held term {pi['held_term_mW_per_pixel']:.3e} mW/pixel; "
                  f"bound {pi['held_bound_mW_per_pixel']:.3e}); stage-2 weights (w2, w3) = {tuple(r['weights'])}; "
                  f"resolution {r['resolution_mW_per_pixel']:.3e} mW/pixel.", "",
                  "| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |",
                  "| --- | --- | --- | --- | --- | --- |",
                  f"| original (feasible: {o['feasible']}) | ({o['F1_rank']}, {o['F2_encoded']}, {o['F3_encoded']}) | "
                  f"{o['separation_normalized']:.3f} | {o['fidelity_weighted_delta_e2000']:.3f} | "
                  f"{o['power_mW_per_pixel_area_weighted']:.4e} | {365 + 384000 * o['power_mW_per_pixel_area_weighted']:.0f} |"]
        lookup = {vec(p): p for p in r["front"]}
        lookup.update({vec(p["point"]): p["point"] for p in r["payoff_table"]})
        reps = {k: lookup[tuple(v)] for k, v in r["representatives"].items()}
        for name, p in reps.items():
            lines.append(f"| **{name}** | {vec(p)} | {p['separation_normalized']:.3f} | "
                         f"{p['fidelity_weighted_delta_e2000']:.3f} | {p['power_mW_per_pixel_area_weighted']:.4e} | "
                         f"{p['nexus_one_screen_mW_area_weighted']:.0f} |")
        lines += ["", "Pairwise modeled power differences between representatives (unrendered):", "",
                  "| Pair | Δ power (mW/pixel) | Resolvable? |", "| --- | --- | --- |"]
        for (a, pa), (b, pb) in itertools.combinations(reps.items(), 2):
            d = pa["power_mW_per_pixel_area_weighted"] - pb["power_mW_per_pixel_area_weighted"]
            lines.append(f"| {a} − {b} | {d:+.3e} | {'yes' if abs(d) > r['resolution_mW_per_pixel'] else 'NO'} |")
        lines += ["", "Sampled nondominated points (encoded):", "", "| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for p in r["front"]:
            lines.append(f"| {p['F1_rank']} | {p['F2_encoded']} | {p['F3_encoded']} | {p['separation_normalized']:.3f} | "
                         f"{p['fidelity_weighted_delta_e2000']:.3f} | {p['power_mW_per_pixel_area_weighted']:.3e} | "
                         f"{', '.join(p['sources'])} |")
        cmp = r["phase2a_comparison"]
        lines += ["", f"Phase 2A palettes on the same domains and constraints: {len(cmp)}; dominated by a sampled Math 5 "
                  f"point: {sum(c['dominated_by_math5_front'] for c in cmp)}."]
    lines += ["", "## Secondary: restricted Lee & Song lookup table", ""]
    for key, e in doc["secondary_lut"].items():
        lines.append(f"- {key}: {e['status']}; roles without any LUT candidate: {', '.join(e['roles_without_lut_candidates'])}; "
                     f"originals in LUT: {sum(v['original_in_lut'] for v in e['per_role'].values())}/11.")
    (OUT / "math5_summary.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    run()
