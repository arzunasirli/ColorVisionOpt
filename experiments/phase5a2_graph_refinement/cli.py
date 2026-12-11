"""CLI: python -m experiments.phase5a2_graph_refinement.cli --input PAGE.html --output OUT [--mode eager|lazy] [--corrections FILE]"""
import argparse
from pathlib import Path

from .api import refine_html


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--corrections", type=Path)
    p.add_argument("--mode", choices=("eager", "lazy"), default="eager")
    p.add_argument("--time-limit", type=float, default=120.0)
    args = p.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        p.error("Use an empty output path")
    result = refine_html(args.input, args.output, args.corrections, args.mode, args.time_limit)
    print(result["status"], args.output / "refinement_result.json")


if __name__ == "__main__":
    main()
