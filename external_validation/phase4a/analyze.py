"""Reproduce Phase 4A from the local, Git-ignored third-party files."""

import csv
from collections import Counter
from io import BytesIO, StringIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.stats import rankdata

from colorvisionopt.brettel import brettel_tritan_srgb
from colorvisionopt.color_metrics import (
    delta_e_2000, gamut_statistics, hex_to_srgb, simulate_srgb, srgb_to_lab,
)

from common import HERE, RAW, write_csv
from oled_model.powertutor_model import unit_power

SCENARIOS = ("normal", "protanopia", "deuteranopia", "tritanopia")
BOOTSTRAPS = 5000
SEEDS = {"typical": 20261209, "atypical": 20261210, "oled": 20261211}


def read_csv(archive, member, *, dictionaries=False):
    stream = StringIO(archive.read(member).decode("utf-8-sig"))
    return list((csv.DictReader if dictionaries else csv.reader)(stream))


def spearman(x, y):
    """Spearman with mean ranks for ties, over the last axis."""
    a = rankdata(x, axis=-1)
    b = rankdata(y, axis=-1)
    a -= a.mean(axis=-1, keepdims=True)
    b -= b.mean(axis=-1, keepdims=True)
    norm = np.sqrt(np.sum(a * a, axis=-1) * np.sum(b * b, axis=-1))
    numerator = np.sum(a * b, axis=-1)
    return np.divide(numerator, norm, out=np.full_like(norm, np.nan), where=norm > 0)


def interval(values):
    return np.nanquantile(values, [0.025, 0.975]).tolist()


def parse_matrix(rows, palette):
    """Verify symmetric missingness and values, retaining a single upper triangle."""
    if rows[0][1:] != palette or [r[0] for r in rows[1:]] != palette:
        raise ValueError("Matrix axes disagree with the deposited palette")
    raw = np.array([r[1:] for r in rows[1:]])
    if not np.array_equal(raw, raw.T):
        raise ValueError("Inconsistent mirrored observations or missingness")
    scores = np.array([[float(v) if v not in ("NA", "") else np.nan for v in row]
                       for row in raw])
    seen = scores[np.isfinite(scores)]
    if np.any((seen < 0) | (seen > 7)):
        raise ValueError("Dissimilarity outside the deposited scale")
    i, j = np.triu_indices(len(palette), k=1)
    observed = np.isfinite(scores[i, j])
    return i[observed], j[observed], scores[i[observed], j[observed]], int(
        np.count_nonzero(np.isfinite(scores.diagonal()))
    )


def raw_hex(signed):
    """Reproduce the atypical export-to-label crosswalk, using byte truncation."""
    return "#%02X%02X%02X" % tuple(int((channel + 1) * 127.5) for channel in json.loads(signed))


def atypical_score(raw):
    """Map signed ordinal responses (-4 most similar, +4 most dissimilar) to 0–7."""
    value = float(raw)
    if value not in (-4, -3, -2, -1, 1, 2, 3, 4):
        raise ValueError("Unexpected signed response")
    return int(value + 4 - (value > 0))


def audit_anomaly(archive, member, palette):
    rows = read_csv(archive, member)
    i, j, y, self_pairs = parse_matrix(rows, palette)
    observed = {tuple(sorted((palette[a], palette[b]))): value for a, b, value in zip(i, j, y)}
    content = archive.read(member)
    aliases = [name for name in archive.namelist()
               if "/color_atypical/" in name and name.endswith(".csv")
               and "__MACOSX" not in name and name != member
               and archive.getinfo(name).file_size == len(content) and archive.read(name) == content]
    linkage_tokens = {Path(name).name.split()[0].encode() for name in aliases}
    palette_set = set(palette)
    raw_counts = Counter()
    best_overlap = best_mean_matches = 0
    with ZipFile(RAW / "osf-code.zip") as code:
        for nested in code.namelist():
            is_atypical = nested.startswith("color_blind")
            with ZipFile(BytesIO(code.read(nested))) as sessions:
                for name in sessions.namelist():
                    if "/data/" not in name or not name.endswith(".csv") or "__MACOSX" in name:
                        continue
                    payload = sessions.read(name)
                    raw_counts["files_scanned"] += 1
                    if any(token in payload or token in name.encode() for token in linkage_tokens):
                        raw_counts["identifier_matches"] += 1
                    if not is_atypical:
                        continue
                    pairs = {}
                    trial_records = set()
                    for row in csv.DictReader(StringIO(payload.decode("utf-8-sig"))):
                        if not (row.get("Catch") == "0" and row.get("trials_2.thisN")
                                and row.get("Circle1_colour") and row.get("Circle2_colour")
                                and row.get("similarity")):
                            continue
                        pair = tuple(sorted(raw_hex(row[col]) for col in ("Circle1_colour", "Circle2_colour")))
                        if not set(pair) <= palette_set:
                            raw_counts["nonpalette_trial_rows"] += 1
                            continue
                        try:
                            score = atypical_score(row["similarity"])
                        except ValueError:
                            raw_counts["invalid_trial_rating_rows"] += 1
                            continue
                        trial = (row.get("trials_2.thisN"), row.get("response_time"), pair, score)
                        if trial in trial_records:
                            raw_counts["duplicate_trial_rows"] += 1
                            continue
                        trial_records.add(trial)
                        pairs.setdefault(pair, []).append(score)
                    if not pairs:
                        continue
                    raw_counts["atypical_sessions_with_compatible_main_ratings"] += 1
                    raw_counts["pairs_repeated_within_available_sessions"] += sum(
                        len(v) > 1 for v in pairs.values()
                    )
                    shared = observed.keys() & pairs.keys()
                    exact = sum(bool(np.mean(pairs[pair]) == observed[pair]) for pair in shared)
                    best_overlap, best_mean_matches = max(
                        (best_overlap, best_mean_matches), (len(shared), exact)
                    )
    return {
        "processed_identical_aliases": len(aliases),
        "unique_nonself_pairs": len(observed),
        "self_pairs": self_pairs,
        "maximum_nominal_pairs_per_atypical_participant": 81,
        "raw_files_scanned": raw_counts["files_scanned"],
        "matching_identifier_files": raw_counts["identifier_matches"],
        "atypical_raw_sessions_with_compatible_main_ratings": raw_counts[
            "atypical_sessions_with_compatible_main_ratings"],
        "unmatched_hex_trial_rows": raw_counts["nonpalette_trial_rows"],
        "invalid_raw_rating_rows": raw_counts["invalid_trial_rating_rows"],
        "duplicate_export_rows_detected": raw_counts["duplicate_trial_rows"],
        "within_session_pairs_with_multiple_trial_records": raw_counts[
            "pairs_repeated_within_available_sessions"],
        "best_single_raw_session_pair_overlap": best_overlap,
        "best_overlap_exact_pair_means": best_mean_matches,
        "primary_disposition": "Unreconciled. Excluded from primary estimate; included unchanged in sensitivity.",
    }


def simulations(rgb, *, clip=True):
    return [
        rgb,
        simulate_srgb(rgb, "protanopia", clip=clip),
        simulate_srgb(rgb, "deuteranopia", clip=clip),
        brettel_tritan_srgb(rgb, clip=clip),
    ]


def human():
    summary = []
    distributions = []
    plot_values = {}
    with ZipFile(RAW / "osf-data.zip") as archive:
        palette = np.load(BytesIO(archive.read("data 2/hex_code/original_color_order.npy")),
                          allow_pickle=False).tolist()
        assert len(palette) == len(set(palette)) == 93
        alternate = np.load(BytesIO(archive.read("data 2/hex_code/new_color_order.npy")),
                            allow_pickle=False).tolist()
        assert set(alternate) == set(palette)
        rgb = np.vstack([hex_to_srgb(h) for h in palette])
        labs = [srgb_to_lab(v) for v in simulations(rgb)]
        distances = np.array([delta_e_2000(lab[:, None], lab[None, :]) for lab in labs])
        meta = {
            "nominal_stimuli": len(palette),
            "possible_nonself_pairs_per_participant": len(palette) * (len(palette) - 1) // 2,
            "gamut": {s: gamut_statistics(v) for s, v in zip(SCENARIOS, simulations(rgb, clip=False))},
            "cohort_audit": {},
        }
        for cohort, folder in (("typical", "color_neurotypical"), ("atypical", "color_atypical")):
            records = []
            counts = Counter()
            for name in sorted(archive.namelist()):
                if not (f"/{folder}/renamed_participant_matrices/" in name and name.endswith(".csv")
                        and "__MACOSX" not in name):
                    continue
                i, j, y, self_pairs = parse_matrix(read_csv(archive, name), palette)
                counts["source_participants"] += 1
                counts["removed_self_pairs"] += self_pairs
                counts["observed_nonself_pairs_before_exclusions"] += len(y)
                correlations = spearman(distances[:, i, j], np.broadcast_to(y, (4, len(y))))
                if len(y) < 3 or not np.isfinite(correlations).all():
                    counts["insufficient_or_constant_participants"] += 1
                    continue
                anomaly = cohort == "atypical" and len(y) + self_pairs > 81
                if anomaly:
                    if "anomaly" in meta:
                        raise ValueError("Multiple unexpected matrices exceed the trial design")
                    meta["anomaly"] = audit_anomaly(archive, name, palette)
                records.append((anomaly, len(y), correlations))
            counts["missing_nonself_pairs_before_exclusions"] = (
                counts["source_participants"] * meta["possible_nonself_pairs_per_participant"]
                - counts["observed_nonself_pairs_before_exclusions"]
            )
            meta["cohort_audit"][cohort] = dict(counts)
            sets = [("primary", [r for r in records if not r[0]])]
            if cohort == "atypical":
                sets.append(("include_anomaly", records))
            for variant, rows in sets:
                x = np.stack([r[2] for r in rows])
                n = len(x)
                rng = np.random.default_rng(SEEDS[cohort])
                index = rng.integers(0, n, (BOOTSTRAPS, n))
                diff = x - x[:, :1]
                boot_rho = np.median(x[index], axis=1)
                boot_diff = np.median(diff[index], axis=1)
                if variant == "primary":
                    plot_values[cohort] = (x, diff)
                for k, scenario in enumerate(SCENARIOS):
                    lo, hi = interval(boot_rho[:, k])
                    dlo, dhi = interval(boot_diff[:, k])
                    q1, q3 = np.quantile(x[:, k], [.25, .75])
                    summary.append({
                        "cohort": cohort, "analysis": variant, "scenario": scenario,
                        "participants": n, "nonself_participant_pairs": sum(r[1] for r in rows),
                        "median_rho": np.median(x[:, k]), "rho_ci_low": lo, "rho_ci_high": hi,
                        "rho_q1": q1, "rho_q3": q3, "median_paired_delta": np.median(diff[:, k]),
                        "delta_ci_low": dlo, "delta_ci_high": dhi,
                        "positive_delta_n": int(np.count_nonzero(diff[:, k] > 0)),
                    })
                    if variant == "primary":
                        edges = np.linspace(-1, 1, 21)
                        for metric, samples in (("rho", x[:, k]), ("delta", diff[:, k])):
                            bins, _ = np.histogram(samples, edges)
                            for left, right, count in zip(edges[:-1], edges[1:], bins):
                                distributions.append({
                                    "cohort": cohort, "scenario": scenario, "metric": metric,
                                    "bin_left": round(left, 2), "bin_right": round(right, 2),
                                    "participants": int(count),
                                })
    write_csv("human_summary.csv", summary)
    write_csv("human_distributions.csv", distributions)
    return {"audit": meta, "summary": summary}, plot_values


def concordance(x, y):
    """Counting prediction ties as half credit, ignoring outcome ties."""
    i, j = np.triu_indices(len(x), 1)
    signs = np.sign(y[i] - y[j])
    usable = signs != 0
    if not usable.any():
        return np.nan
    return np.mean((1 + np.sign(x[i][usable] - x[j][usable]) * signs[usable]) / 2)


def oled():
    with ZipFile(RAW / "open_data.zip") as archive:
        rows = read_csv(archive, "material/res_test/aggregated.csv", dictionaries=True)
    assert len({r["ID"] for r in rows}) == len(rows)
    brightness = np.array([int(r["Brightness"]) for r in rows])
    outcome = np.array([float(r["Display_ENERGY_AVG_UWS"]) for r in rows])
    channels = [tuple(int(r[k]) for k in ("RougeMesuré", "VertMesuré", "BleuMesuré")) for r in rows]
    score = np.array([unit_power(rgb) for rgb in channels])
    assert np.isfinite(outcome).all() and np.all((brightness >= 0) & (brightness <= 100))
    rng = np.random.default_rng(SEEDS["oled"])
    summary = {}
    strata_table = []
    for variant in ("primary_1_to_100", "sensitivity_include_zero"):
        keep = brightness > 0 if variant == "primary_1_to_100" else np.ones(len(rows), dtype=bool)
        b, x, y = brightness[keep], score[keep], outcome[keep]
        pooled_predictors = np.stack((b, x, x * b / 100), axis=-1)
        pooled = []
        pooled_boots = []
        for name, predictor in zip(("brightness_only", "content_only", "brightness_times_content"),
                                   pooled_predictors.T):
            draw = np.random.default_rng(SEEDS["oled"])
            boots = []
            for start in range(0, BOOTSTRAPS, 250):
                idx = draw.integers(0, len(y), (min(250, BOOTSTRAPS - start), len(y)))
                boots.extend(spearman(predictor[idx], y[idx]))
            lo, hi = interval(boots)
            pooled_boots.append(np.asarray(boots))
            pooled.append({"predictor": name, "rho": float(spearman(predictor, y)),
                           "ci_low": lo, "ci_high": hi})
        per_stratum = []
        boot_strata = []
        for level in np.unique(b):
            selection = b == level
            count = int(selection.sum())
            xs, ys = x[selection], y[selection]
            rho = float(spearman(xs, ys)) if count >= 5 else np.nan
            conc = concordance(xs, ys) if np.isfinite(rho) else np.nan
            row = {
                "analysis": variant, "brightness_level": int(level), "scenarios": count,
                "included": bool(np.isfinite(rho)),
                "content_rho": rho if np.isfinite(rho) else None,
                "content_concordance": conc if np.isfinite(conc) else None,
            }
            strata_table.append(row)
            if not row["included"]:
                continue
            idx = rng.integers(0, count, (BOOTSTRAPS, count))
            boot_strata.append(spearman(xs[idx], ys[idx]))
            per_stratum.append(row)
        # In a resample with constant ranks, that stratum contributes no rank coefficient.
        boot = np.nanmean(boot_strata, axis=0)
        measured_rhos = [row["content_rho"] for row in per_stratum]
        summary[variant] = {
            "scenarios_pooled": len(y),
            "brightness_levels_observed": len(np.unique(b)),
            "strata_included": len(per_stratum),
            "scenarios_in_included_strata": sum(r["scenarios"] for r in per_stratum),
            "mean_of_exact_brightness_stratum_rhos": np.mean(measured_rhos),
            "mean_rho_ci": interval(boot),
            "median_exact_brightness_rho": np.median(measured_rhos),
            "negative_rho_strata": sum(v < 0 for v in measured_rhos),
            "zero_rho_strata": sum(v == 0 for v in measured_rhos),
            "mean_content_concordance": np.mean([r["content_concordance"] for r in per_stratum]),
            "brightness_only_within_stratum_rho": None,
            "brightness_only_within_stratum_concordance": 0.5,
            "pooled": pooled,
            "pooled_gated_minus_brightness_rho": pooled[2]["rho"] - pooled[0]["rho"],
            "pooled_gated_minus_brightness_ci": interval(pooled_boots[2] - pooled_boots[0]),
        }
    write_csv("oled_by_brightness.csv", strata_table)
    write_csv("oled_pooled_summary.csv", [
        {"analysis": variant, "scenarios": result["scenarios_pooled"], **row}
        for variant, result in summary.items() for row in result["pooled"]
    ])
    return summary, strata_table


def main():
    human_result, plot_values = human()
    oled_result, strata = oled()
    from confusion import evaluate, plot
    from figures import human_oled_figures
    confusion_result = evaluate()
    human_oled_figures(plot_values, strata, oled_result)
    plot(confusion_result)
    (HERE / "empirical_results.json").write_text(json.dumps(
        {"bootstrap_replicates": BOOTSTRAPS, "seeds": SEEDS,
         "human": human_result, "oled": oled_result, "confusion": confusion_result},
        indent=2, allow_nan=False,
    ) + "\n")


if __name__ == "__main__":
    main()
