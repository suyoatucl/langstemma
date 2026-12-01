"""Alignment tables: one row per locus, one column per layer.

The table puts the readings of every layer of a case side by side.
A second table gives each reading a class letter: two
layers share a letter at a locus when a chain of collations joins them and
every collation on it explains its downstream reading (by design or by a
convention). Layers without a reading at the locus are left empty (``?``
in NEXUS).

Designed changes and conventions count as agreement, and the classes do
not show direction: evidence such as a loss in an upstream layer (type UL)
stays in the apparatus. Only layers joined by a collation of the case can
share a class.

The class table can go into tools that read a plain table of witnesses
(such as Stemmaweb) or, as NEXUS, into phylogenetic software.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from ..align.loci import build_all_loci
from ..case import Case, SourceReader
from ..collate.project import compare, needs_provider
from ..sounds import SoundProvider

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass
class AlignmentRow:
    doculect: str
    concept: str
    gloss: str
    readings: dict[str, str] = field(default_factory=dict)  # node -> readings joined with " / "
    classes: dict[str, str] = field(default_factory=dict)  # node -> class letter


def node_name(source: str, layer: str) -> str:
    return f"{source}:{layer}"


def alignment_table(case: Case, reader: SourceReader, provider: SoundProvider | None,
                    statuses: Iterable[str] = ("accepted", "candidate")) -> tuple[list[str], list[AlignmentRow], list[str]]:
    """Return the layer names, the rows, and the collations left out (no sound provider)."""
    statuses = tuple(statuses)
    nodes: list[str] = []
    rows: dict[tuple[str, str], AlignmentRow] = {}
    joins: dict[tuple[str, str], list[tuple[str, str]]] = {}
    skipped: list[str] = []
    for col in case.collations:
        up = node_name(col.upstream.source, col.upstream.layer)
        down = node_name(col.downstream.source, col.downstream.layer)
        for n in (up, down):
            if n not in nodes:
                nodes.append(n)
        s = build_all_loci(case, col, reader)
        for locus in s.paired + s.only_upstream + s.only_downstream:
            row = rows.setdefault(locus.key, AlignmentRow(locus.doculect, locus.concept, locus.gloss or ""))
            if not row.gloss and locus.gloss:
                row.gloss = locus.gloss
            if locus.upstream:
                row.readings[up] = " / ".join(r.text for r in locus.upstream)
            if locus.downstream:
                row.readings[down] = " / ".join(r.text for r in locus.downstream)
        if needs_provider(col.scribe) and provider is None:
            skipped.append(col.id)
            continue
        comps, _, _ = compare(case, col, reader, provider, statuses)
        for c in comps:
            if c.explained:
                joins.setdefault(c.locus.key, []).append((up, down))
    nodes = _upstream_first(nodes, [(node_name(c.upstream.source, c.upstream.layer),
                                     node_name(c.downstream.source, c.downstream.layer)) for c in case.collations])
    order = {n: i for i, n in enumerate(nodes)}
    for key, row in rows.items():
        parent = {n: n for n in row.readings}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for a, b in joins.get(key, []):
            if a in parent and b in parent:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[max(ra, rb, key=order.get)] = min(ra, rb, key=order.get)
        letters: dict[str, str] = {}
        for n in sorted(row.readings, key=order.get):
            root = find(n)
            if root not in letters:
                letters[root] = LETTERS[len(letters)] if len(letters) < len(LETTERS) else "Z"
            row.classes[n] = letters[root]
    ordered = sorted(rows.values(), key=lambda r: (r.doculect, int(r.concept) if r.concept.isdigit() else 0,
                                                    r.concept))
    return nodes, ordered, skipped


def _upstream_first(nodes: list[str], edges: list[tuple[str, str]]) -> list[str]:
    """Order layers so that each comes after the layers upstream of it."""
    ups: dict[str, list[str]] = {n: [] for n in nodes}
    for a, b in edges:
        if a != b and a not in ups[b]:
            ups[b].append(a)
    placed: list[str] = []

    def place(n: str, seen: frozenset[str] = frozenset()) -> None:
        if n in placed or n in seen:
            return
        for u in ups[n]:
            place(u, seen | {n})
        placed.append(n)

    for n in nodes:
        place(n)
    return placed


def _row_id(case_id: str, r: AlignmentRow) -> str:
    return f"{case_id}:{r.doculect}:{r.concept}"


def write_alignment(case_id: str, nodes: list[str], rows: list[AlignmentRow], out_dir: str | Path) -> list[Path]:
    """Write ``alignment.tsv``, ``alignment-classes.tsv`` and ``alignment-classes.nex``."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    readings, classes, nexus = out_dir / "alignment.tsv", out_dir / "alignment-classes.tsv", \
        out_dir / "alignment-classes.nex"
    with open(readings, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id", "doculect", "concept", "gloss"] + nodes)
        for r in rows:
            w.writerow([_row_id(case_id, r), r.doculect, r.concept, r.gloss] + [r.readings.get(n, "") for n in nodes])
    with open(classes, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id"] + nodes)
        for r in rows:
            w.writerow([_row_id(case_id, r)] + [r.classes.get(n, "") for n in nodes])
    lines = ["#NEXUS", "", "[Reading classes of the alignment table; one character per locus.]", "",
             "BEGIN DATA;", f"  DIMENSIONS NTAX={len(nodes)} NCHAR={len(rows)};",
             f'  FORMAT DATATYPE=STANDARD MISSING=? GAP=- SYMBOLS="{LETTERS[:10]}";',
             "  MATRIX"]
    width = max(len(n) for n in nodes) + 3 if nodes else 0
    for n in nodes:
        name = "'" + n + "'"
        lines.append(f"    {name:<{width}}" + "".join(r.classes.get(n, "?") for r in rows))
    lines += ["  ;", "END;", ""]
    nexus.write_text("\n".join(lines), encoding="utf-8")
    return [readings, classes, nexus]
