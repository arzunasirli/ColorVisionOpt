"""R6E: Math 7 box enumerator with an indexed inheritance lookup.

Subclass of the frozen `math7.pareto_boxes.Enumerator`. Only `Enumerator.step`'s linear scan over every finished box is replaced; the
box solvers, the child rule, the record format, the statistics, `save`/`to_state` and the checkpoint format are inherited unchanged,
so a state written by either class loads in the other.

Inheritance rules reproduced exactly (a box `b` is a pair (b2, b3) of inclusive upper bounds; None = unbounded):
  R1. a finished box o with status INFEASIBLE and o a superset of b           -> b is INFEASIBLE;
  R2. a finished box o with status CERTIFIED, o a superset of b, and the vector of o inside b (v2 <= b2 and v3 <= b3)
                                                                              -> b is CERTIFIED with that vector.
UNRESOLVED records are never indexed and never used. A geometric superset alone never certifies anything: R2 requires the vector test.

Data structures (None is stored as +infinity, so every comparison is a plain numeric one):
  * R1: one staircase (Pareto-maximal infeasible boxes; x ascending, y strictly descending). "some infeasible o has o2 >= b2 and
    o3 >= b3" is one bisect.
  * R2: per distinct certified vector v one staircase of the maximal certified boxes carrying v. The distinct vectors are kept in numpy
    arrays (v2, v3) in lexicographic order (F1 descending, F2, F3). The candidates for b are the vectors with v2 <= b2 and v3 <= b3
    (one vectorised mask); b inherits iff some candidate's staircase contains b. Candidates are tried best-lexicographic first.
Keeping only maximal boxes is lossless for both rules: a dropped box is a subset of a kept box with the same status and vector.
"""
from __future__ import annotations

import heapq
from bisect import bisect_left, bisect_right

import numpy as np

from math7.pareto_boxes import CERTIFIED, INFEASIBLE, Enumerator, contains, superset

INF = float("inf")


def _k(x):
    return INF if x is None else x


class Staircase:
    """Pareto-maximal set of (x, y) with x ascending and y strictly descending; answers 'exists (x', y') with x' >= x and y' >= y'."""
    __slots__ = ("xs", "ys", "src")

    def __init__(self):
        self.xs, self.ys, self.src = [], [], []

    def __len__(self):
        return len(self.xs)

    def find(self, x, y):
        """Return the stored source box of a dominating element, or None."""
        i = bisect_left(self.xs, x)
        if i < len(self.xs) and self.ys[i] >= y:
            return self.src[i]
        return None

    def add(self, x, y, src):
        if self.find(x, y) is not None:
            return False
        j = bisect_right(self.xs, x)
        i = j
        while i > 0 and self.ys[i - 1] <= y:      # elements with x' <= x and y' <= y are dominated by the new one
            i -= 1
        self.xs[i:j], self.ys[i:j], self.src[i:j] = [x], [y], [src]
        return True


class InheritanceIndex:
    def __init__(self):
        self.infeasible = Staircase()
        self.keys = []                      # (-F1, F2, F3) of each distinct certified vector, ascending = lexicographically best first
        self.vecs = []
        self.stairs = []
        self.of = {}                        # vector -> Staircase
        self.v2 = np.empty(0, dtype=np.int64)
        self.v3 = np.empty(0, dtype=np.int64)
        self.inserted = 0

    def add(self, box, rec):
        """Index one finished record. UNRESOLVED (or any status other than CERTIFIED/INFEASIBLE) is ignored."""
        st = rec["status"]
        x, y = _k(box[0]), _k(box[1])
        if st == INFEASIBLE:
            self.inserted += self.infeasible.add(x, y, tuple(box))
        elif st == CERTIFIED:
            v = tuple(rec["vector"])
            s = self.of.get(v)
            if s is None:
                s = self.of[v] = Staircase()
                key = (-v[0], v[1], v[2])
                p = bisect_left(self.keys, key)
                self.keys.insert(p, key)
                self.vecs.insert(p, v)
                self.stairs.insert(p, s)
                self.v2 = np.insert(self.v2, p, v[1])
                self.v3 = np.insert(self.v3, p, v[2])
            self.inserted += s.add(x, y, tuple(box))

    def lookup(self, box):
        """None, or (INFEASIBLE, None, source_box), or (CERTIFIED, vector, source_box). `box` itself must not be indexed."""
        x, y = _k(box[0]), _k(box[1])
        s = self.infeasible.find(x, y)
        if s is not None:
            return INFEASIBLE, None, s
        if self.vecs:
            for i in np.flatnonzero((self.v2 <= x) & (self.v3 <= y)):
                s = self.stairs[i].find(x, y)
                if s is not None:
                    return CERTIFIED, self.vecs[i], s
        return None

    def size(self):
        return {"infeasible_maximal": len(self.infeasible), "distinct_vectors": len(self.vecs),
                "certified_maximal": sum(len(s) for s in self.stairs)}


def linear_lookup(items, box, all_matches=False):
    """The original rule of Enumerator.step (reference): first record, in insertion order, that is a different superset with
    INFEASIBLE status, or CERTIFIED status and its vector inside the box. `items` iterates (box, record). With all_matches=True the
    list of every matching (status, vector) is returned instead (used by tests for inconsistent synthetic states)."""
    found = []
    for other, rec in items:
        if not superset(other, box) or other == box:
            continue
        if rec["status"] == INFEASIBLE:
            r = (INFEASIBLE, None, other)
        elif rec["status"] == CERTIFIED and contains(box, rec["vector"]):
            r = (CERTIFIED, tuple(rec["vector"]), other)
        else:
            continue
        if not all_matches:
            return r
        found.append(r)
    return found if all_matches else None


class IndexedEnumerator(Enumerator):
    """Enumerator with the indexed inheritance lookup. Same constructor as Enumerator."""

    def __init__(self, solve_box, state=None):
        self.index = InheritanceIndex()
        super().__init__(solve_box, state)

    def _load(self, state):
        super()._load(state)
        self.index = InheritanceIndex()
        for b, r in self.done.items():              # same order as the original scan
            self.index.add(b, r)

    def step(self):
        _, box = heapq.heappop(self.pending)
        self.queued.discard(box)
        hit = self.index.lookup(box)
        if hit is not None:
            status, z, other = hit
            if status == INFEASIBLE:
                rec = {"status": INFEASIBLE, "source": f"inherited_infeasible:{other}"}
                self.done[box] = rec
                self.index.add(box, rec)
                self.stats["inherited_infeasible"] += 1
                return
            rec = {"status": CERTIFIED, "vector": list(z), "source": f"inherited:{other}"}
            self.done[box] = rec
            self.index.add(box, rec)
            self.stats["inherited"] += 1
            self._children(box, z)
            return
        out = self.solve_box(*box)
        self.stats["box_solves"] += 1
        self.stats["solver_calls"] += out.calls
        self.stats["solve_time_s"] += out.runtime_s
        rec = {"status": out.status, "source": "solved", "calls": out.calls, "runtime_s": out.runtime_s, "notes": out.notes}
        if out.status == CERTIFIED:
            z = tuple(out.vector)
            rec["vector"] = list(z)
            if z in self.points:
                self.stats["duplicate_vectors"] += 1
            else:
                self.points[z] = list(out.assignment)
            self._children(box, z)
        self.done[box] = rec
        self.index.add(box, rec)
