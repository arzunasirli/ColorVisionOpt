# Math 13B: independent ε-coverage verification (CP-SAT)

The results are in [`MATH13B_REPORT.md`](MATH13B_REPORT.md). This phase uses the isolated Math 13 environment, `math13/.venv`; see `math13/README.md`.

## Commands (from the repository root)

```sh
# 1. export the accepted raw separation levels and Math 10 tolerances (project env, read only)
PYTHONPATH=src:. .venv/bin/python -B -m math13b.extract_inputs

# 2. coverage verification (CP-SAT, strict 300 s budget; about 12 s on the M1)
PYTHONPATH=. math13/.venv/bin/python -B -m math13b.coverage

# 3. tests
PYTHONPATH=. math13/.venv/bin/python -B -m unittest math13b.math13b_tests -v
```

## Outputs

| File | Contents |
| --- | --- |
| `results/inputs.json` | Raw levels, tolerances, rounding bounds and source SHA-256 |
| `results/coverage_results.json` | Per-cover verdicts, raw CP-SAT statuses, runtimes, counterexamples and input SHA-256 |
| `results/run_log.txt` | Run log |
