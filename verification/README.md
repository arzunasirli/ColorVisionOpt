# Enumeration oracle (Math 2)

An independent, standard-library-only exhaustive solver for tiny synthetic instances of the discrete color-assignment problem in [`references/MATHEMATICAL_FORMULATION.md`](../references/MATHEMATICAL_FORMULATION.md). It exists to check the production solver. It is not part of the production package.

It contains no color science, CVD simulation, OLED model, screenshot processing or MILP. Every table is an input. Fixtures are synthetic.

| File | Contents |
| --- | --- |
| `enumeration_oracle.py` | Oracle library and command-line tool |
| `oracle_tests.py` | Tests (`unittest`) |
| `fixtures/tie_instance.json` | Hand-checked synthetic instance |

## Test command

From the repository root, with Python 3.10 or later:

```sh
python3 -B -m unittest discover -s verification -p "oracle_tests.py" -v
```

The test file is deliberately not named `test_*.py`, so a plain `pytest` run of the main project does not collect it.

## Input contract (JSON)

```json
{
  "description": "optional free text",
  "roles":      {"A": ["a1", "a2"], "B": ["b1", "b2"]},
  "fidelity":   {"A": {"a1": 0, "a2": 2}, "B": {"b1": 0, "b2": 1}},
  "power":      {"A": {"a1": 4, "a2": 1}, "B": {"b1": 2, "b2": 2}},
  "power_constant": 10,
  "edges":      [{"roles": ["A", "B"], "separation": {"a1": {"b1": 5, "b2": 5}, "a2": {"b1": 3, "b2": 5}}}],
  "pair_power": [{"roles": ["B", "A"], "table": {"b1": {"a1": 0, "a2": 1}, "b2": {"a1": 0, "a2": 0}}}],
  "conflicts":  [[["A", "a2"], ["B", "b1"]]]
}
```

- **`roles`** maps each role to its nonempty list of distinct candidate names. These lists are the role domains.
- **Values are integers.** Floats, booleans and strings are rejected. Integer fixtures keep the oracle exact. This is the oracle's convention only and does not restrict the production solver.
- **Tables are complete.** `fidelity` and `power` need exactly one entry per role and candidate.
  - Each `edges` entry is indexed `separation[a][b]`, with `a` a candidate of the first listed role and `b` of the second. `pair_power` uses `table` in the same way. Every candidate pair needs an entry.
  - A pair may appear at most once per list, in either orientation.
- **Defaults:** `power_constant` defaults to 0. `pair_power` and `conflicts` are optional.
- **`edges`** must be nonempty. The separation values are taken as given (already reduced over scenarios, normalized and scaled).
- **Conflicts:** each conflict lists two or more distinct roles, each with one candidate. An assignment violates the conflict when it selects all of them. Contrast and critical-separation failures are given in this form.
- **Rejected:** unknown top-level keys and duplicate JSON keys.

## Semantics

- `F1 = min_edges separation` (maximize).
- `F2 = sum fidelity` (minimize).
- `F3 = power_constant + sum power + sum pair_power` (minimize).
- **Budgets:** optional integers. `F2 <= eps2` and `F3 <= eps3`, with equality admissible.
- **Dominance:** `u` dominates `v` when it is no worse in all three objectives and differs from `v`.
- **Enumeration cap:** at most 1,000,000 assignments, counted as the product of the domain sizes. Larger instances raise `EnumerationLimitError` before any enumeration, and the cap cannot be raised.

## Library API

| Function | Returns |
| --- | --- |
| `load_instance(path)`, `loads_instance(text)`, `parse_instance(dict)` | Validated `Instance` |
| `evaluate(inst, {role: candidate}, eps2, eps3)` | Objectives, hard violations and budget violations for any palette. An original palette outside the domains is reported with objectives `None`. |
| `pareto_front(inst, eps2, eps3)` | Complete nondominated set among admissible assignments, with every attaining assignment and the counts of all, hard-feasible and admissible assignments |
| `maximize_separation(inst, eps2, eps3)` | Stage 1: `z*` and every admissible vector attaining it, including dominated ones |
| `epsilon_constraint(inst, eps2, eps3, w2, w3)` | Stage 1, then the minimum of `G = w2*F2 + w3*F3` subject to `F1 >= z*`. Weights must be positive integers. Every vector tied at `G*` is returned. |
| `lexicographic_optimum(inst, order)` | Lexicographic optimum for an objective order |
| `payoff_table(inst)`, `range_weights(table)` | Payoff table and the weights `(w2, w3) = (R3, R2)` |
| `epsilon_sweep(inst, eps2_values, eps3_values, w2, w3)` | Nondominated points over a budget grid |

Statuses are `OPTIMAL` or `INFEASIBLE`. Assignments are tuples of candidate names in `roles` order.

The payoff orders are fixed by the oracle: `(F1, F2, F3)`, `(F2, F1, F3)` and `(F3, F1, F2)`. Production must use the same orders, or pass explicit weights, before comparing stage-2 results.

## Command line

```sh
python3 -B verification/enumeration_oracle.py verification/fixtures/tie_instance.json --eps3 13 [--eps2 N] [--weights W2 W3]
```

The tool prints JSON with these keys:

- the budgets;
- assignment, hard-feasible and admissible counts;
- the unbudgeted payoff table;
- the weights used;
- `pareto_front`, `stage1` and `epsilon_constraint`.

Each point appears as `{"objectives": {"F1", "F2", "F3"}, "assignments": [{role: candidate}]}`. Invalid input exits with code 2 and prints a message to stderr.

## Limitations

- Pure Python. A synthetic 6-role, 10-candidate instance at the cap took about 6 s for `pareto_front` and 5 s for `epsilon_constraint` on the development M1. A full grid sweep repeats that cost per cell.
- Witness lists hold every attaining assignment, so heavily degenerate instances near the cap use more memory.
- To compare against production, its tables must be expressed as the same integers. Floating-point production values need an agreed conversion first.
- Exactness here is with respect to the given tables. It says nothing about the scientific validity of those tables.
