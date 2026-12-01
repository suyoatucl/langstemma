"""Read general tables: CSV, TSV and JSON Lines.

A mapping tells the reader which column holds what::

    format: jsonl            # csv, tsv or jsonl
    doculect: {value: wob}   # a constant, or {column: name}
    concept: {column: concept_id}
    gloss: {column: english}
    layers: {data: asjp}     # layer name -> column
    row: {column: id}        # optional; the line number is used otherwise

The reader keeps every other column in ``extra``.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Iterator

from .base import AdapterError, Record


def _get(spec: Any, row: dict[str, Any], what: str) -> str:
    if spec is None:
        return ""
    if isinstance(spec, dict) and "value" in spec:
        return str(spec["value"])
    if isinstance(spec, dict) and "column" in spec:
        if spec["column"] not in row:
            raise AdapterError(f"column {spec['column']!r} for {what} not found")
        v = row[spec["column"]]
        return "" if v is None else str(v)
    raise AdapterError(f"mapping for {what} must be {{value: ...}} or {{column: ...}}")


def _rows(path: Path, fmt: str) -> Iterator[dict[str, Any]]:
    if fmt == "jsonl":
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if line.strip():
                    try:
                        yield json.loads(line)
                    except ValueError as exc:
                        raise AdapterError(f"{path}:{n}: invalid JSON: {exc}") from exc
    elif fmt in ("csv", "tsv"):
        with open(path, encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f, delimiter="\t" if fmt == "tsv" else ",")
    else:
        raise AdapterError(f"unknown table format {fmt!r}")


def records(path: str | Path, witness: str, mapping: dict[str, Any]) -> Iterator[Record]:
    path = Path(path)
    fmt = mapping.get("format") or {".jsonl": "jsonl", ".tsv": "tsv"}.get(path.suffix, "csv")
    layers = mapping.get("layers") or {}
    if not layers:
        raise AdapterError("mapping needs at least one layer")
    used = {s.get("column") for s in [mapping.get(k) for k in ("doculect", "concept", "gloss", "row")]
            if isinstance(s, dict)} | set(layers.values())
    for n, row in enumerate(_rows(path, fmt), 1):
        yield Record(
            witness=witness,
            row=_get(mapping.get("row"), row, "row") or str(n),
            doculect=_get(mapping.get("doculect"), row, "doculect"),
            concept=_get(mapping.get("concept"), row, "concept"),
            layers={name: "" if row.get(col) is None else str(row.get(col)) for name, col in layers.items()},
            gloss=_get(mapping.get("gloss"), row, "gloss") or None,
            extra={k: str(v) for k, v in row.items() if k not in used and v not in (None, "")},
        )
