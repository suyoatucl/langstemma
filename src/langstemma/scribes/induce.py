"""Induce candidate conventions of a transcriber.

For loci that a scribe model does not explain, the projected reading is
aligned with the actual reading symbol by symbol. Each mismatch is traced
back to the upstream segment that produced the expected symbol. Counting
(doculect, segment, expected, actual) over all loci shows which
differences recur. Recurring ones are candidate conventions; the author
reviews them before they become rules. Single occurrences stay in the
apparatus as variants.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Iterable

from ..align.segments import GAP, align, asjp_symbols, similarity
from .engine import Projection


@dataclass
class Candidate:
    doculect: str
    segment: str
    expected: str
    actual: str
    count: int = 0
    examples: list[str] = field(default_factory=list)


def traced_symbols(p: Projection) -> list[tuple[str, str]]:
    """Pairs (output symbol, upstream segment) in output order.

    Rewrites that replace one symbol by one symbol keep the positions; in
    that case the final symbols are used. Otherwise the symbols before
    rewriting are returned.
    """
    pairs = []
    for step in p.steps:
        if step.how in ("boundary", "dropped") or not step.output:
            continue
        for sym in asjp_symbols(step.output):
            pairs.append((sym, step.segment))
    final = asjp_symbols(p.text)
    if len(final) == len(pairs):
        pairs = [(f, seg) for f, (_, seg) in zip(final, pairs)]
    return pairs


def induce(comparisons: Iterable, projection: Callable[[str, str], Projection],
           min_count: int = 2, min_similarity: float = 0.5) -> list[Candidate]:
    found: dict[tuple[str, str, str, str], Candidate] = {}
    for c in comparisons:
        if c.explained:
            continue
        best = None
        for u in c.locus.upstream:
            p = projection(u.text, c.locus.doculect)
            for a in c.actual:
                s = similarity(asjp_symbols(p.text), asjp_symbols(a))
                if best is None or s > best[0]:
                    best = (s, p, a)
        if best is None or best[0] < min_similarity:
            continue
        _, p, actual = best
        traced = traced_symbols(p)
        pairs = align([s for s, _ in traced], asjp_symbols(actual))
        i = 0
        for x, y in pairs:
            seg = traced[i][1] if x != GAP and i < len(traced) else ""
            if x != GAP:
                i += 1
            if x == y:
                continue
            key = (c.locus.doculect, seg, x, y)
            cand = found.setdefault(key, Candidate(*key))
            cand.count += 1
            if len(cand.examples) < 3:
                cand.examples.append(c.locus.gloss or c.locus.concept)
    out = [c for c in found.values() if c.count >= min_count]
    out.sort(key=lambda c: (c.doculect, -c.count, c.segment))
    return out
