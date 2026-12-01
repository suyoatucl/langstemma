"""Build the loci of a collation: one doculect and one concept, with the
readings of the upstream and the downstream layer."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from ..adapters import Record
from ..adapters.asjp import split_cell
from ..case import Case, Collation, SourceReader


@dataclass
class Reading:
    text: str
    record: Record


@dataclass
class Locus:
    doculect: str
    concept: str  # Concepticon id
    gloss: str | None = None
    upstream: list[Reading] = field(default_factory=list)
    downstream: list[Reading] = field(default_factory=list)

    @property
    def key(self) -> tuple[str, str]:
        return self.doculect, self.concept


def _splits(case: Case, source: str) -> bool:
    """Whether one cell of this source can hold several synonyms."""
    src = case.sources[source]
    return src.adapter == "asjp-lists" or bool(src.mapping.get("split_synonyms"))


def _collect(case: Case, reader: SourceReader, source: str, layer: str,
             skipped: Counter) -> dict[tuple[str, str], tuple[str | None, list[Reading]]]:
    dmap = case.doculect_map(source)
    split = _splits(case, source)
    out: dict[tuple[str, str], tuple[str | None, list[Reading]]] = defaultdict(lambda: (None, []))
    for r in reader.records(source):
        text = r.layers.get(layer, "")
        if not text:
            skipped[f"{source}: empty {layer}"] += 1
            continue
        if not r.concepticon:
            skipped[f"{source}: no Concepticon id"] += 1
            continue
        key = (dmap[r.doculect], r.concepticon)
        gloss, readings = out[key]
        for t in (split_cell(text) if split else [text]):
            readings.append(Reading(t, r))
        out[key] = (gloss or r.gloss, readings)
    return out


def _order(key: tuple[str, str]) -> tuple:
    return key[0], int(key[1]) if key[1].isdigit() else 0, key[1]


@dataclass
class LociSet:
    """Loci of a collation: paired, and those found on one side only."""

    paired: list[Locus]
    only_upstream: list[Locus]
    only_downstream: list[Locus]
    skipped: Counter


def build_all_loci(case: Case, collation: Collation, reader: SourceReader) -> LociSet:
    skipped: Counter = Counter()
    up = _collect(case, reader, collation.upstream.source, collation.upstream.layer, skipped)
    down = _collect(case, reader, collation.downstream.source, collation.downstream.layer, skipped)
    paired = [Locus(k[0], k[1], down[k][0] or up[k][0], up[k][1], down[k][1])
              for k in sorted(set(up) & set(down), key=_order)]
    only_up = [Locus(k[0], k[1], up[k][0], up[k][1], []) for k in sorted(set(up) - set(down), key=_order)]
    only_down = [Locus(k[0], k[1], down[k][0], [], down[k][1]) for k in sorted(set(down) - set(up), key=_order)]
    skipped["loci only upstream"] = len(only_up)
    skipped["loci only downstream"] = len(only_down)
    return LociSet(paired, only_up, only_down, skipped)


def build_loci(case: Case, collation: Collation, reader: SourceReader) -> tuple[list[Locus], Counter]:
    """Loci present in both layers, sorted by doculect and concept."""
    s = build_all_loci(case, collation, reader)
    return s.paired, s.skipped
