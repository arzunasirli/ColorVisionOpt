# Math 13: independent CP-SAT cross-validation

This phase checks the accepted finite models (Math 5, Math 7 and Math 10) with OR-Tools CP-SAT, an independent solver, and checks CP-SAT against the Math 2 exhaustive enumeration oracle. The results are in [`MATH13_REPORT.md`](MATH13_REPORT.md).

## Isolated environment

The phase uses its own environment. The project `.venv` and its dependencies are not touched, and `math13/.venv` is ignored by git through the root `.venv/` rule.

```sh
# any CPython 3.13 on PATH (reference 3.13.11); no Homebrew-specific path is required
python3.13 -m venv math13/.venv
math13/.venv/bin/pip install -r math13/requirements-math13.lock   # ortools==9.15.6755
```

## Commands (from the repository root)

```sh
# full experiment: strict 300 s budget, writes math13/results/ (about 240 s on the M1)
PYTHONPATH=. math13/.venv/bin/python -B -m math13.run_math13

# tests: the algorithmic tests take about 0.5 s; the stored-result tests read results/
PYTHONPATH=. math13/.venv/bin/python -B -m unittest math13.math13_tests -v
```

## Inputs (read only)

- `verification/enumeration_oracle.py`, `verification/fixtures/tie_instance.json`
- `triobjective/instances/*.json`, `triobjective/results/math5_results.json`
- `math7/state/{darkly-8.followup,flatly-8,lux-8}.json`
- `math10/state/*.json`

`results/math13_results.json` records the SHA-256 of each input.

## Outputs

| File | Contents |
| --- | --- |
| `results/math13_results.json` | Full record of every check |
| `results/comparison_summary.csv` | Summary table |
| `results/run_log.txt` | Run log |
