"""Read the ASJP Database's own list format (``lists.txt``).

Each language block starts with ``NAME{classification}``, followed by a
line of numbers (classification code, latitude, longitude, population, WALS
and ISO codes) and then one line per item::

    1 I\tuo //
    3 we\tuo m3n //
    9 all\tXXX //

Synonyms are separated by a comma, ``XXX`` marks a missing item, and text
after ``//`` is a comment. In this layer synonyms share one cell; the CLDF
release splits them into separate rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

from .base import Record

LANG = re.compile(r"^([A-Z0-9_]+)\{(.*)\}\s*$")
ITEM = re.compile(r"^\s*(\d+)\s+([^\t]+?)\t(.*?)\s*(?://(.*))?$")


@dataclass
class AsjpList:
    name: str
    classification: str
    header: str
    items: dict[int, tuple[str, str, str]] = field(default_factory=dict)  # number -> (gloss, cell, comment)


def read_lists(path: str | Path, doculects: Iterable[str] | None = None) -> dict[str, AsjpList]:
    wanted = set(doculects) if doculects is not None else None
    lists: dict[str, AsjpList] = {}
    current: AsjpList | None = None
    expect_header = False
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            m = LANG.match(line)
            if m:
                name = m.group(1)
                current = AsjpList(name, m.group(2), "") if wanted is None or name in wanted else None
                if current is not None:
                    lists[name] = current
                expect_header = True
                continue
            if current is None:
                continue
            if expect_header:
                current.header = line.strip()
                expect_header = False
                continue
            im = ITEM.match(line)
            if im:
                current.items[int(im.group(1))] = (im.group(2).strip(), im.group(3).strip(), (im.group(4) or "").strip())
    return lists


def records(path: str | Path, witness: str, doculects: Iterable[str] | None = None,
            layer: str = "lists") -> Iterator[Record]:
    """One record per item cell; the cell keeps its synonyms together."""
    for name, lst in read_lists(path, doculects).items():
        for number, (gloss, cell, comment) in sorted(lst.items.items()):
            if not cell or cell == "XXX":
                continue
            extra = {"comment": comment} if comment else {}
            yield Record(witness=witness, row=f"{name}-{number}", doculect=name, concept=str(number),
                         layers={layer: cell}, gloss=gloss, extra=extra)


def split_cell(cell: str) -> list[str]:
    """Split a cell into its synonyms."""
    return [s.strip() for s in cell.split(",") if s.strip() and s.strip() != "XXX"]
