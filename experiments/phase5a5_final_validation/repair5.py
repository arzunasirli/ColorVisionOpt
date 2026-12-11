"""Phase 5A5: Phase 5A4 repair with contextual selection semantics (semantics5) and a declared resource preflight.

    repair_page(page, dest, ..., order=(2, 1, 3), policy="F5") -> dict   (Phase 5A4 keys plus `preflight`, `semantic.review_queue`)

Resource limits are declared constants (RULES.md R1-R3). A page over a limit returns status RESOURCE_LIMIT before any
analysis: no palette, no validation claim.
"""
from contextlib import contextmanager
from time import perf_counter

from experiments.phase5a4_semantic_preservation import repair4, semantics as s4
from . import semantics5

MAX_ELEMENTS = 15_000           # R1: DOM elements in the document
MAX_SCROLL_HEIGHT = 30_000      # R2: document scroll height in CSS px
MAX_PAGE_SECONDS = 60.0         # R3: wall-clock limit for one repair (passed to the Phase 5A3 loop as its deadline)

PREFLIGHT_JS = "() => ({elements: document.getElementsByTagName('*').length, height: document.documentElement.scrollHeight})"


def preflight(page):
    t0 = perf_counter()
    m = page.evaluate(PREFLIGHT_JS)
    over = [f"{m['elements']} elements > {MAX_ELEMENTS}"] * (m["elements"] > MAX_ELEMENTS) + \
           [f"{m['height']} px scroll height > {MAX_SCROLL_HEIGHT}"] * (m["height"] > MAX_SCROLL_HEIGHT)
    return {"elements": m["elements"], "scroll_height": m["height"], "limits": {"elements": MAX_ELEMENTS, "scroll_height": MAX_SCROLL_HEIGHT,
            "page_seconds": MAX_PAGE_SECONDS}, "exceeded": over, "preflight_s": perf_counter() - t0}


@contextmanager
def detector():
    s4.scan, s4.relations = semantics5.scan, semantics5.relations
    try:
        yield
    finally:
        s4.scan, s4.relations = semantics5.SCAN4, semantics5.RELATIONS4


def repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3), policy="F5"):
    pre = preflight(page)
    if pre["exceeded"]:
        return {"status": "RESOURCE_LIMIT", "preflight": pre, "palette": None, "schema_stage": "phase5a5",
                "abstain_reason": "declared resource limit exceeded: " + "; ".join(pre["exceeded"])}
    limit = perf_counter() + MAX_PAGE_SECONDS
    deadline = min(deadline, limit) if deadline else limit
    with detector():
        result = repair4.repair_page(page, dest, patch, deadline, max_iter, generic_edges, adaptive, order, policy)
    if result["status"] == "LIMIT" and perf_counter() >= deadline:
        result["status"] = "RESOURCE_LIMIT"          # the declared per-page runtime limit was reached (not the iteration cap)
        result["abstain_reason"] = f"runtime limit {MAX_PAGE_SECONDS:g} s reached"
    result["preflight"] = pre
    result["semantic"]["review_queue"] = semantics5.review_queue(result["semantic"]["suggestions_for_review"])
    result["schema_stage"] = "phase5a5"
    return result
