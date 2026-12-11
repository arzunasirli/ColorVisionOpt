"""CLI: python -m experiments.phase5a4_semantic_preservation.cli --input PAGE --output EMPTY_DIR
       [--separation-first] [--policy F5|P] [--no-adaptive] [--no-generic-edges] [--corrections FILE]"""
import argparse
from pathlib import Path

from .api import refine_html


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--corrections", type=Path)
    p.add_argument("--time-limit", type=float, default=120.0)
    p.add_argument("--policy", choices=("F5", "P"), default="F5")
    p.add_argument("--separation-first", action="store_true")
    p.add_argument("--no-adaptive", action="store_true")
    p.add_argument("--no-generic-edges", action="store_true")
    a = p.parse_args()
    if a.output.exists() and any(a.output.iterdir()):
        p.error("Use an empty output path")
    r = refine_html(a.input, a.output, a.corrections, "eager", a.time_limit, generic_edges=not a.no_generic_edges,
                    adaptive=not a.no_adaptive, order=(1, 2, 3) if a.separation_first else (2, 1, 3), policy=a.policy)
    print(r["status"], a.output / "refinement_result.json")


if __name__ == "__main__":
    main()
