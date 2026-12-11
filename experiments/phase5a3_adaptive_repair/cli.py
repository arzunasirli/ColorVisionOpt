"""CLI: python -m experiments.phase5a3_adaptive_repair.cli --input PAGE.html --output OUT [--corrections FILE]
       [--no-adaptive] [--no-generic-edges] [--min-deviation]"""
import argparse
from pathlib import Path

from .api import refine_html


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--corrections", type=Path)
    p.add_argument("--time-limit", type=float, default=120.0)
    p.add_argument("--no-adaptive", action="store_true")
    p.add_argument("--no-generic-edges", action="store_true")
    p.add_argument("--min-deviation", action="store_true", help="objective order fidelity, separation, power")
    a = p.parse_args()
    if a.output.exists() and any(a.output.iterdir()):
        p.error("Use an empty output path")
    r = refine_html(a.input, a.output, a.corrections, "eager", a.time_limit, generic_edges=not a.no_generic_edges,
                    adaptive=not a.no_adaptive, order=(2, 1, 3) if a.min_deviation else (1, 2, 3))
    print(r["status"], a.output / "refinement_result.json")


if __name__ == "__main__":
    main()
