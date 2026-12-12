# R6E: indexed inheritance lookup for the exact enumerator

**Result: the indexed enumerator passed every correctness check with 0 mismatches and is ready for a bounded K = 16 continuation. On matched 50-solve workloads from the three R6C checkpoints it was 6.3×, 4.2× and 2.2× faster end to end (darkly, flatly, lux). The lookup itself was about 3,000–5,100× faster by median. No long enumeration was run.**

The speedups are measured on 50-box-solve workloads taken from the heads of the pending queues. They are not estimates for a long run, and nothing here says the K = 16 fronts can be completed.

## 1. Implementation

`research_finalization/r6e_indexed.py` (179 lines). `IndexedEnumerator` subclasses the frozen `math7.pareto_boxes.Enumerator`; `math7` is unchanged. It replaces only the linear scan in `step`. The box solvers, child rule, record format, statistics, `save`/`to_state` and checkpoint format are inherited, so a checkpoint written by either class loads in the other (tested both ways).

Rules preserved exactly (box = inclusive bounds (b2, b3), `None` = unbounded, stored as +∞):
- **R1:** a finished INFEASIBLE superset makes the box INFEASIBLE.
- **R2:** a finished CERTIFIED superset makes the box CERTIFIED with its vector, only if the vector lies inside the box (v2 ≤ b2 and v3 ≤ b3). A geometric superset alone never certifies anything.
- UNRESOLVED records are never indexed or used.

Structures:
- **R1:** one staircase of the maximal infeasible boxes, so the query is one bisect.
- **R2:**
  - one staircase of maximal certified boxes per distinct vector;
  - the distinct vectors are kept in numpy arrays (v2, v3) in lexicographic order;
  - candidates for a box come from one vectorised mask, and it inherits if some candidate's staircase contains it.
- Dropping non-maximal boxes loses nothing, because a dropped box is a subset of a kept box with the same status and vector.
- Inherited records are indexed too, as in the original scan.
- Reload rebuilds the index from `done` in stored order. The inherited record keeps a valid source box, written as `inherited:<box>`.

## 2. Correctness validation (before any solver run)

| Check | Result |
|---|---|
| Staircase against brute force (300 random sets, all query points) | pass |
| Adversarial cases: unbounded coordinates, boundary equality, infeasible supersets, certified vector outside the target, UNRESOLVED supersets, duplicate boxes, ties, overlapping boxes | pass |
| 3,000 random inconsistent states (UNRESOLVED mixed in): indexed result exists iff the linear rule has a match, and it is one the linear rule could return (contradictory states did occur) | pass |
| 400 consistent states: exact equality with the linear first match, after each insertion and after index reconstruction | pass |
| Reduced instances, 30 seeds × (exhaustive-oracle solver, tiny-MILP solver): both enumerators' complete fronts equal the exhaustive oracle; all finished boxes (status, vector) and the inheritance counts agree | pass |
| Ties, duplicates and overlap (30 seeds, `dup=True`); an infeasible instance | pass |
| Checkpoint interrupted after 3 solves, resumed original→indexed, indexed→original, indexed→indexed: saved state identical to the original format, result equal to the uninterrupted run | pass |
| Injected UNRESOLVED box: never a source, remains unresolved after reload, run stops `unresolved_boxes` | pass |

**Replay of the stored R6C checkpoints** (`r6e/validation.json`; no solver):
- **Pop order:** it is reconstructible exactly. `done` is in insertion order and each pop inserts its own record, so `done[:p]` is the set of finished boxes pop p saw.
- **Indexed vs stored:** the indexed lookup was compared with the stored decision for every pop. The source box is not compared, only status and vector.

| | pops checked | inherited / infeasible / solved | mismatches |
|---|---:|---|---:|
| darkly-16 | 62,222 | 59,153 / 1,229 / 1,840 | 0 |
| flatly-16 | 52,384 | 49,050 / 1,214 / 2,120 | 0 |
| lux-16 | 37,158 | 32,882 / 1,636 / 2,640 | 0 |

- **Original linear rule on the same prefix:** run on a random sample of 600 inherited and 300 solved pops per instance. It agreed with both the indexed lookup and the stored decision in all 2,700 cases.
- **Final-state differential:** 1,294 / 1,444 / 1,343 unfinished boxes (all pending boxes plus boxes derived from finished ones, with moved bounds and random bound pairs). Linear and indexed results agreed on every box, and every indexed source box was a real finished superset with the stated status and vector.
- **Reload:** `IndexedEnumerator(None, state)` and `Enumerator(None, state)` write back a state identical to the stored one. A reloaded index has the same size and the same answers as the one built by incremental insertion.

**Limitations:**
- The replay checks decisions, not which superset was the source.
- The stored checkpoints are consistent states, so contradictory records are exercised only on synthetic states.
- The first solves of a long run are not replayable until they happen.

## 3. Benchmark (`r6e/benchmark.json`; Apple M1)

**Lookup only (no solver; identical boxes for both implementations, 600 per instance, 0 result mismatches).**

| | darkly-16 | flatly-16 | lux-16 |
|---|---:|---:|---:|
| Finished boxes | 62,222 | 52,384 | 37,158 |
| Linear latency, median / mean / p95 | 24.9 / 18.8 / 32.8 ms | 20.5 / 18.6 / 27.6 ms | 14.7 / 11.3 / 16.7 ms |
| Indexed latency, median / mean / p95 | 4.9 / 6.6 / 10.8 µs | 4.3 / 5.9 / 12.4 µs | 5.0 / 5.6 / 8.8 µs |
| Speedup, median / mean | 5,119× / 2,831× | 4,813× / 3,148× | 2,945× / 2,044× |
| Index build, median of 3 | 0.086 s | 0.047 s | 0.037 s |
| Insert, mean / p95 | 0.81 / 0.63 µs | 1.01 / 1.00 µs | 1.00 / 0.96 µs |
| Insert max (new distinct vector, `np.insert`) | 227 µs | 686 µs | 116 µs |
| Extra memory for the index | 0.78 MB | 0.75 MB | 0.90 MB |
| Checkpoint reload, original / indexed class | 0.010 / 0.055 s | 0.009 / 0.050 s | 0.008 / 0.043 s |

The index holds 35 / 32 / 59 maximal infeasible boxes and 1,805 / 2,088 / 2,581 maximal certified boxes over 1,413 / 1,368 / 1,664 distinct vectors. The linear reference is the original loop (`linear_lookup`) and is checked above to behave identically. The real `Enumerator.step` is timed in the end-to-end runs.

**End to end (real MILP solver, same checkpoint, same solver construction, 50 box solves each, total 138 s of the 300 s cap).** The original and indexed runs produced identical vector sets, identical finished-box status and vectors, identical pending queues, and identical box-solve, solver-call, inheritance and duplicate counts.

| | darkly-16 | flatly-16 | lux-16 |
|---|---:|---:|---:|
| Pops (50 solves + inheritances) | 1,146 | 1,276 | 846 |
| Original: wall / solver time / non-solver share | 44.4 s / 7.9 s / 82% | 40.0 s / 9.8 s / 76% | 25.3 s / 11.5 s / 55% |
| Indexed: wall / solver time / non-solver share | 7.05 s / 7.0 s / 0.2% | 9.6 s / 9.6 s / 0.1% | 11.6 s / 11.6 s / 0.1% |
| **End-to-end speedup** | **6.3×** | **4.2×** | **2.2×** |
| Box solves per second, original → indexed | 1.13 → 7.09 | 1.25 → 5.20 | 1.97 → 4.30 |
| New vectors found in the 50 solves (same in both) | 29 | 32 | 27 |

- **Where the time goes:** the non-solver time fell from 14–37 s to about 0.01 s per run (ratios of 1,400–3,700× are approximate, since the indexed value is at the timer's rounding floor). Solver time is within ±11% between the two runs. This is run-to-run variation, since both used the same solver and made the same calls.
- **Share of overhead:** it matches the R6C measurement (79% / 67% / 50%). The 50-solve workloads are the largest pending boxes and not an average of a long run.
- **After the change:** the indexed run is solver-bound.

## 4. Acceptance criteria

| Criterion | Met |
|---|---|
| Zero correctness mismatches | yes (0 across replay, samples, differentials, reload, synthetic and oracle tests) |
| Reduced-instance fronts match the exhaustive oracle | yes (60 oracle and MILP runs, plus 30 tie-heavy runs) |
| Checkpoint reload preserves behaviour | yes, in both directions |
| No change to certification guarantees | yes: statuses and vectors equal; UNRESOLVED never inherited from; `math7` and historical checkpoints untouched |
| Demonstrable end-to-end improvement | yes: 6.3×, 4.2×, 2.2× |
| Memory suitable for 8 GB | yes: index under 1 MB extra; benchmark peak RSS 247 MB (three states loaded) |
| Manifests valid | yes: 70/70 and 77/77 OK |

## 5. Readiness for bounded K = 16 continuation

**Ready.**
- It can resume the R6C checkpoints (`r6c/state/*.r6c.json`) directly through the same class. Use isolated copies, as in R6C.
- Certification of the new vectors should go through the unchanged R6C identity-based flow.
- A continuation will be limited by the MILP solves, at roughly 4–7 box solves per second on these workloads against about 1.1–2 before.
- I make no claim about how many more boxes the K = 16 fronts need. Pending boxes were not decreasing in R6B and R6C.
- Any front still needs the independent global query. Completeness is not implied by this change.

## 6. Reproduction

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6e_validate        # ~76 s, no solver
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6e_benchmark --solves 50   # ~172 s, 138 s of solver
PYTHONPATH=src:. .venv/bin/python -B -m unittest research_finalization.r6e_tests -v      # 13 tests, ~6 s
```
Outputs are in `research_finalization/r6e/` (`validation.json`, `benchmark.json`, `*.stdout`). The checkpoints were only read. The matplotlib cache was directed to the scratch directory.

## 7. Changed files (all new, uncommitted)

`research_finalization/{R6E_REPORT.md, r6e_indexed.py, r6e_validate.py, r6e_benchmark.py, r6e_tests.py, r6e/}`. No tracked file was modified.

Suggested commit message:

```
perf(research): indexed inheritance lookup for the Math 7 box enumerator (R6E)

IndexedEnumerator subclasses the frozen Enumerator and replaces only the linear
superset scan with staircase indexes (R1 infeasible, R2 certified with the vector-inside
test). 0 mismatches over 151,764 replayed pops from the R6C checkpoints, linear-rule
samples, final-state differentials, reload round trips, synthetic adversarial states and
exhaustive-oracle reduced instances. Matched 50-solve runs: lookup 15-25 ms -> 5 us,
end-to-end 6.3x / 4.2x / 2.2x (darkly/flatly/lux). No enumeration continued.
```
