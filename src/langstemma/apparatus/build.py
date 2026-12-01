"""Build apparatus rows from pre-coded loci and merge coding decisions.

Rows have stable ids ``case:collation:doculect:concept``, so a first pass
or a review can be merged back after the apparatus is rebuilt.

Order of authority when rows are merged:
automatic defaults < first pass (``first-pass.yaml``) < second pass
(``second-pass.yaml``: the first pass revised after the check against the
printed source and other new evidence, plus the first coding of rows that
the new evidence created) < review (``review-log.csv``). A revised row keeps
its first-pass type in ``prior_type``, so the effect of the check can be
counted.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

import yaml

from ..collate.precode import Precoded
from .schema import AUTO_PRECODES, COLUMNS, DEFAULT_TYPE, TYPES


def row_id(case_id: str, collation_id: str, doculect: str, concept: str) -> str:
    return f"{case_id}:{collation_id}:{doculect}:{concept}"


def _facets(code: str | None) -> dict[str, str]:
    if not code or code not in TYPES:
        return {"level": "", "greg": "", "cause": "", "reversible": "", "weight": ""}
    _, level, greg, cause, rev, weight = TYPES[code]
    return {"level": level, "greg": greg, "cause": cause, "reversible": rev, "weight": weight}


# When a designed change has several flags, the type is the first of these.
DESIGNED_ORDER = ("TD", "TS", "SM", "RE", "NT")


def _designed_type(flags: list[str]) -> str:
    codes = {f.split(":")[0] for f in flags}
    for code in DESIGNED_ORDER:
        if code in codes:
            return code
    return "NONE"


def _rationale(p: Precoded, label: str, glosses: dict[tuple[str, str], str]) -> str:
    if p.precode == "identical":
        return f"Reproduced by {label} alone; nothing lost."
    if p.precode == "designed" and p.rules:
        return f"Reproduced by {label}; rules applied: " + ", ".join(p.rules) + "."
    if p.precode == "designed":
        parts = []
        if "TD" in p.flags:
            parts.append("tone deleted")
        sm = [f[3:] for f in p.flags if f.startswith("SM:")]
        if sm:
            parts.append("merged " + "; ".join(sm))
        if "RE" in p.flags:
            parts.append("re-expanded by the profile")
        return f"Reproduced by {label} without conventions: " + (", ".join(parts) or "no loss") + "."
    if p.precode == "habit":
        return "Reproduced only with the transcriber's conventions: " + "; ".join(p.rules) + "."
    if p.precode == "misplaced":
        other = glosses.get((p.locus.doculect, p.other_concept or ""), p.other_concept)
        adj = " The two concepts are neighbours in the downstream list." if any(
            f.endswith(":adjacent") for f in p.flags) else ""
        return f"The downstream reading equals the expected reading of {other}.{adj}"
    if p.precode == "affix":
        return "One reading has all the words of the other plus at least one more."
    if p.precode == "upstream-missing":
        return "The downstream has this locus; the upstream witness does not."
    if p.precode == "layer":
        return "The two layers of one witness differ."
    return ""


def rows_from_precoded(case_id: str, collation_id: str, label: str, items: Iterable[Precoded]) -> list[dict]:
    items = list(items)
    glosses = {(p.locus.doculect, p.locus.concept): p.locus.gloss or p.locus.concept for p in items}
    rows = []
    for p in items:
        c = p.comparison
        code = DEFAULT_TYPE.get(p.precode)
        if p.precode == "designed":
            code = _designed_type(p.flags)
        down_concept = next((r.record.concept for r in p.locus.downstream), "")
        row = {k: "" for k in COLUMNS}
        row.update({
            "id": row_id(case_id, collation_id, p.locus.doculect, p.locus.concept),
            "case": case_id, "collation": collation_id, "doculect": p.locus.doculect,
            "concept": p.locus.concept, "gloss": p.locus.gloss or "", "downstream_concept": down_concept,
            "upstream": " / ".join(u.text for u in p.locus.upstream),
            "expected": " / ".join(c.expected) if c else "",
            "downstream": " / ".join(d.text for d in p.locus.downstream),
            "similarity": f"{c.similarity:.2f}" if c else "",
            "precode": p.precode, "flags": "; ".join(p.flags), "rules": "; ".join(p.rules),
            "type": code or "", "rationale": _rationale(p, label, glosses),
            "coder": "langstemma", "status": "auto" if p.precode in AUTO_PRECODES else "pending",
        })
        row.update(_facets(code))
        rows.append(row)
    return rows


def load_first_pass(path: str | Path) -> dict[str, dict]:
    """Read first-pass decisions: ``entries`` keyed by row id."""
    path = Path(path)
    if not path.exists():
        return {}
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    coder, date = d.get("coder", ""), str(d.get("date", ""))
    out = {}
    for rid, e in (d.get("entries") or {}).items():
        e = dict(e)
        e.setdefault("coder", coder)
        e.setdefault("coded_on", date)
        out[rid] = e
    return out


def merge_first_pass(rows: list[dict], decisions: dict[str, dict], status: str = "first-pass",
                     keep_prior: bool = False) -> list[str]:
    """Apply coding decisions; return ids of decisions that matched no row.

    With ``keep_prior`` (the revision after the archetype check) the type the
    row had before is kept in ``prior_type``. An entry may set its own
    ``status`` (a row coded for the first time in the second pass keeps
    ``first-pass``).
    """
    by_id = {r["id"]: r for r in rows}
    unused = []
    for rid, e in decisions.items():
        row = by_id.get(rid)
        if row is None:
            unused.append(rid)
            continue
        code = e.get("type", row["type"])
        if keep_prior and row["status"] not in ("auto", "pending"):
            row["prior_type"] = row["type"]
        row["type"] = code
        row.update(_facets(code))
        for k in ("level", "greg", "cause", "reversible", "weight", "departs", "rationale",
                  "archetype_reading", "archetype_page", "coder", "coded_on"):
            if e.get(k) not in (None, ""):
                row[k] = str(e[k])
        row["status"] = e.get("status", status)
    return unused


def read_review_log(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


REVIEW_LOG_COLUMNS = ["id", "field", "old", "new", "reviewer", "date", "note"]


def apply_review_log(rows: list[dict], log: list[dict]) -> list[str]:
    """Replay review changes in order; return ids not found."""
    by_id = {r["id"]: r for r in rows}
    missing = []
    for entry in log:
        row = by_id.get(entry["id"])
        if row is None:
            missing.append(entry["id"])
            continue
        row[entry["field"]] = entry["new"]
        if entry["field"] == "status":
            row["reviewer"], row["reviewed_on"] = entry.get("reviewer", ""), entry.get("date", "")
    return missing


def write_csv(rows: list[dict], path: str | Path, columns: list[str] = COLUMNS) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_csv(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
