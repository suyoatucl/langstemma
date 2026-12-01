"""Read readings checked against a printed source (the archetype sample).

The sample is a CSV kept in ``cases/<case>/archetype/``. Each row records
one reading as printed, with its page, for one locus of the case. For
works in copyright the file holds page references and short readings
only; scans are never stored.

Required columns: ``edition``, ``page``, ``doculect``, ``concept``,
``reading``. Optional: ``checked_by``, ``date``, ``notes``.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterator

from .base import AdapterError, Record

REQUIRED = ("edition", "page", "doculect", "concept", "reading")


def records(path: str | Path, witness: str = "archetype") -> Iterator[Record]:
    path = Path(path)
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise AdapterError(f"{path}: missing column(s) {', '.join(missing)}")
        for n, row in enumerate(reader, 2):
            if not row["reading"].strip():
                continue
            yield Record(witness=witness, row=f"{path.name}:{n}", doculect=row["doculect"].strip(),
                         concept=row["concept"].strip(), concepticon=row["concept"].strip(),
                         layers={"printed": row["reading"].strip()},
                         extra={k: row.get(k, "") for k in ("edition", "page", "checked_by", "date", "notes")
                                if row.get(k)})
