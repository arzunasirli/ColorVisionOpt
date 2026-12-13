"""Solver-free regression checks behind paper figures F2 and F3 (reads stored, accepted states only)."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_paper_figures", ROOT / "paper/evidence/build_paper_figures.py")
bpf = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bpf)


@pytest.fixture(scope="module")
def darkly16():
    return bpf.check_front_and_covers("darkly-16")


def test_darkly8_front_and_covers_match_adopted_claims():
    front, reps, _ = bpf.check_front_and_covers("darkly-8")
    assert len(front) == 666
    assert {k: len(v) for k, v in reps.items()} == {"coarse": 5, "medium": 7, "fine": 25}


def test_darkly16_front_and_covers_match_adopted_claims(darkly16):
    front, reps, _ = darkly16
    assert len(front) == 3990
    assert [round(len(front) / len(reps[k]), 1) for k in ("coarse", "medium", "fine")] == [798.0, 570.0, 102.3]


def test_coverage_check_is_not_vacuous(darkly16):
    """Negative control: dropping any single coarse representative leaves some exact vector uncovered."""
    front, reps, levels = darkly16
    r = reps["coarse"]
    for k in range(len(r)):
        assert not bpf.covered(np.delete(r, k, axis=0), front, levels, bpf.TOLERANCES["coarse"]).all()


def test_nondominance_check_detects_a_dominated_vector(darkly16):
    front = darkly16[0]
    worse = front[:1] - np.array([[1, -1, -1]])          # strictly dominated by the first member
    assert bpf.nondominated_count_violations(np.vstack([front, worse])) == 1


def test_k16_progress_matches_reported_pending_counts():
    rows = bpf.progress()
    assert [rows[(r, "flatly-16")][1] for r in ("r6b", "r6c", "r6f", "r6h")] == [372, 444, 692, 697]
    assert [rows[(r, "lux-16")][1] for r in ("r6b", "r6c", "r6f", "r6h")] == [262, 343, 439, 657]
    assert rows[("r6h", "flatly-16")][0] == 5303 and rows[("r6h", "lux-16")][0] == 3173
    assert rows[("r6g", "darkly-16")] == (3990, 0)


def test_graphical_abstract_nsga2_archive_matches_stored_comparison():
    seed, archive, overlap = bpf.nsga2_median_archive()   # asserts every seed's overlap against the stored record
    assert overlap == 42 and len(archive) > overlap


# --- LaTeX tables T1, T3, T4, T6 (no TeX engine on the host: structural checks only) -----------------------------
TSPEC = importlib.util.spec_from_file_location("build_paper_tables", ROOT / "paper/evidence/build_paper_tables.py")
bpt = importlib.util.module_from_spec(TSPEC)
TSPEC.loader.exec_module(bpt)


def _cells(row):
    import re
    n = 0
    for cell in re.split(r"(?<!\\)&", row):
        m = re.search(r"\\multicolumn\{(\d+)\}", cell)
        n += int(m.group(1)) if m else 1
    return n


@pytest.mark.parametrize("build", ["t1_final_results", "t3_exact_reference", "t4_indexed_enumerator", "t6_robustness"])
def test_tables_build_and_are_structurally_valid(build):
    import re
    tex = getattr(bpt, build)()                       # raises if any number diverges from its artifact
    assert tex.count("\\begin{") == tex.count("\\end{")
    assert tex.count("{") == tex.count("}")
    spec = re.search(r"\\begin\{tabular\}\{@\{\}(.+?)@\{\}\}", tex).group(1)
    ncol = len(re.findall(r"[lcr]|p\{[^}]*\}", spec))
    body = tex.split("\\toprule", 1)[1].split("\\bottomrule", 1)[0]
    rows = [r.strip() for r in body.split("\\\\") if r.strip() and r.strip() != "\\midrule"]
    for row in rows:
        row = row.replace("\\midrule", "").strip()
        assert _cells(row) == ncol, (build, row)
    assert tex == (ROOT / "paper/evidence/tables" / f"{build}.tex").read_text(encoding="utf-8")
