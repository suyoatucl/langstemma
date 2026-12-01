"""The census of reused sources (README, section 5.1).

Steps, for a dataset such as the ASJP Database:

1. Read the bibliography (BibTeX) and link each list to its entries
   through the Source column of the form table.
2. Match each entry against the pattern of every group (author, title,
   URL), and give each matched list the group's relation type:
   R1 taken from another public dataset; R2 digitised from the same
   printed source as another public dataset; R2x from another part of a
   printed work that another public dataset digitised; R3 from a printed
   source with no other public digital witness (not counted).
3. Apply the exceptions recorded when every match was checked by hand:
   ``exclude`` (the pattern matched, but the list does not come from the
   group's source), ``combined`` (the list cites the group's source and
   another one), ``statement`` (the source statement has a slip) and
   ``pointer`` (why a pointer leads to a language with another
   Glottocode: granularity, identity, no-glottocode, not-in-version or
   slip). Every pointer that disagrees must have a reason, so a new
   disagreement after a change of version stops the run.
4. Overlap: is the list's Glottocode in the language table of the other
   witness?
5. Pointers: where the entry gives an identifier of the other witness
   (for example a URL with a language code), does it lead to a language
   with the same Glottocode?
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ..manifest import Lock, witness_dir

RELATIONS = {
    "R1": "taken from another public dataset",
    "R2": "digitised from the same printed source as another public dataset",
    "R2x": "from another part of a printed work that another public dataset digitised",
    "R3": "from a printed source with no other public digital witness found",
}
COUNTED = ("R1", "R2")
POINTER_KINDS = ("granularity", "identity", "no-glottocode", "not-in-version", "slip")


class CensusError(ValueError):
    pass


def parse_bibtex(text: str) -> dict[str, dict[str, str]]:
    """Entries of a BibTeX file: key -> {field: value}. Braces may nest; values may span lines."""
    out: dict[str, dict[str, str]] = {}
    head = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,")
    pos = 0
    while True:
        m = head.search(text, pos)
        if not m:
            return out
        end = _closing(text, m.end())
        body = text[m.end():end]
        fields: dict[str, str] = {}
        p = 0
        fm_re = re.compile(r"\s*(\w+)\s*=\s*\{")
        while True:
            fm = fm_re.match(body, p)
            if not fm:
                break
            q = _closing(body, fm.end())
            fields[fm.group(1).lower()] = re.sub(r"\s+", " ", body[fm.end():q]).strip()
            p = q + 1
            comma = re.compile(r"\s*,").match(body, p)
            if comma:
                p = comma.end()
        out[m.group(2)] = fields
        pos = end + 1


def _closing(text: str, start: int) -> int:
    """Index of the brace that closes the one opened just before ``start``."""
    depth, i = 1, start
    while i < len(text):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise CensusError("unbalanced braces in the bibliography")


@dataclass
class Group:
    id: str
    label: str
    relation: str
    match: re.Pattern
    marker: re.Pattern | None = None
    witness: str | None = None
    pointer: dict[str, str] | None = None
    note: str | None = None


@dataclass
class Census:
    id: str
    title: str
    witness: str
    files: dict[str, str]
    groups: list[Group]
    checks: dict[str, dict[str, str]] = field(default_factory=dict)
    checks_info: dict[str, Any] = field(default_factory=dict)
    directory: Path = Path(".")


def load_census(path: str | Path) -> Census:
    path = Path(path)
    if path.is_dir():
        path = path / "census.yaml"
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if d.get("schema") != "langstemma-census/0.1":
        raise CensusError(f"{path}: schema must be langstemma-census/0.1")
    groups = []
    for g in d.get("groups") or []:
        if g.get("relation") not in RELATIONS:
            raise CensusError(f"group {g.get('id')!r}: relation must be one of {', '.join(RELATIONS)}")
        groups.append(Group(id=g["id"], label=g.get("label", g["id"]), relation=g["relation"],
                            match=re.compile(g["match"], re.I),
                            marker=re.compile(g["marker"], re.I) if g.get("marker") else None,
                            witness=g.get("witness"), pointer=g.get("pointer"), note=g.get("note")))
    checks_path = path.parent / "checks.yaml"
    raw = yaml.safe_load(checks_path.read_text(encoding="utf-8")) if checks_path.exists() else {}
    raw = raw or {}
    checks = {k: dict(raw.get(k) or {}) for k in ("exclude", "combined", "statement", "pointer")}
    for lid, note in checks["pointer"].items():
        if str(note).split(":")[0] not in POINTER_KINDS:
            raise CensusError(f"checks.yaml, pointer {lid}: start with one of {', '.join(POINTER_KINDS)}")
    info = {k: v for k, v in raw.items() if k not in checks}
    src = d.get("source") or {}
    for key in ("witness", "bibliography", "forms", "languages"):
        if not src.get(key):
            raise CensusError(f"{path}: source needs '{key}'")
    return Census(id=d["id"], title=d.get("title", d["id"]), witness=src["witness"],
                  files={k: src[k] for k in ("bibliography", "forms", "languages")}, groups=groups,
                  checks=checks, checks_info=info, directory=path.parent)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _root(lock: Lock, cache: str | Path, wid: str) -> Path:
    entry = lock.witnesses.get(wid)
    if entry is None:
        raise CensusError(f"witness {wid!r} is not in the lock file; run `langstemma pin {wid}`")
    return witness_dir(cache, entry)


def run_census(census: Census, lock: Lock, cache: str | Path) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Return one row per matched list, and one summary row per group."""
    root = _root(lock, cache, census.witness)
    raw_entries = parse_bibtex((root / census.files["bibliography"]).read_text(encoding="utf-8"))
    # braces that protect capitals ({Intercontinental}) would block the patterns
    entries = {k: {f: v.replace("{", "").replace("}", "") for f, v in e.items()} for k, e in raw_entries.items()}
    languages = {r["ID"]: r for r in _read_csv(root / census.files["languages"])}
    keys_of: dict[str, set[str]] = defaultdict(set)
    with open(root / census.files["forms"], encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            for s in (r.get("Source") or "").split(";"):
                if s.strip():
                    keys_of[r["Language_ID"]].add(s.strip())

    other: dict[str, dict[str, Any]] = {}
    for g in census.groups:
        if g.witness and g.witness not in other:
            wroot = _root(lock, cache, g.witness)
            langs = _read_csv(wroot / "cldf" / "languages.csv")
            tables = {"languages": {r["ID"]: r for r in langs}}
            if g.pointer and g.pointer.get("table") and g.pointer["table"] != "languages":
                tables[g.pointer["table"]] = {r["ID"]: r for r in _read_csv(wroot / "cldf" / f"{g.pointer['table']}.csv")}
            other[g.witness] = {"glottocodes": {r.get("Glottocode") for r in langs if r.get("Glottocode")},
                                "tables": tables}

    rows: list[dict[str, str]] = []
    for g in census.groups:
        for lid in sorted(keys_of):
            matched = [k for k in sorted(keys_of[lid]) if k in entries and g.match.search(" | ".join(entries[k].values()))]
            if not matched:
                continue
            k = matched[0]
            e = entries[k]
            text = " | ".join(e.values())
            lang = languages.get(lid, {})
            glotto = lang.get("Glottocode", "")
            decision = "match"
            note = ""
            if lid in census.checks["exclude"]:
                decision, note = "exclude", census.checks["exclude"][lid]
            elif lid in census.checks["combined"]:
                decision, note = "combined", census.checks["combined"][lid]
            statement = census.checks["statement"].get(lid, "")
            row = {"group": g.id, "relation": g.relation, "list": lid, "glottocode": glotto,
                   "transcribers": lang.get("transcribers", ""), "bib_key": k,
                   "sources_of_list": str(len(keys_of[lid])), "author": e.get("author", ""),
                   "year": e.get("year", ""), "title": e.get("title", ""),
                   "marker": "yes" if (g.marker is None or g.marker.search(text)) else "no",
                   "decision": decision, "note": note, "statement_slip": statement,
                   "in_witness": "", "pointer": "", "pointer_glottocode": "", "pointer_agrees": "",
                   "pointer_note": census.checks["pointer"].get(lid, "")}
            if g.witness:
                info = other[g.witness]
                row["in_witness"] = ("yes" if glotto in info["glottocodes"] else "no") if glotto else "no glottocode"
                if g.pointer:
                    pm = re.search(g.pointer["regex"], text)
                    if pm:
                        pid = pm.group(1)
                        row["pointer"] = pid
                        table = info["tables"].get(g.pointer.get("table", "languages"), {})
                        target = table.get(pid)
                        if target is not None and g.pointer.get("language"):
                            target = info["tables"]["languages"].get(target.get(g.pointer["language"], ""))
                        if target is None:
                            row["pointer_agrees"] = "not found"
                        else:
                            row["pointer_glottocode"] = target.get("Glottocode", "")
                            row["pointer_agrees"] = "yes" if target.get("Glottocode") == glotto else "no"
            rows.append(row)

    unknown = [lid for kind in census.checks.values() for lid in kind
               if not any(r["list"] == lid for r in rows)]
    if unknown:
        raise CensusError(f"checks.yaml names lists that no group matched: {', '.join(sorted(set(unknown)))}")
    unexplained = [r["list"] for r in rows if r["pointer_agrees"] in ("no", "not found") and not r["pointer_note"]]
    if unexplained:
        raise CensusError("pointers that disagree need a reason in checks.yaml (pointer): " + ", ".join(unexplained))

    summary = []
    for g in census.groups:
        mine = [r for r in rows if r["group"] == g.id]
        kept = [r for r in mine if r["decision"] != "exclude"]
        summary.append({
            "group": g.id, "label": g.label, "relation": g.relation, "witness": g.witness or "",
            "matched": len(mine), "excluded": len(mine) - len(kept), "lists": len(kept),
            "combined": sum(r["decision"] == "combined" for r in kept),
            "without_marker": sum(r["marker"] == "no" for r in mine),
            "in_witness": sum(r["in_witness"] == "yes" for r in kept),
            "with_glottocode": sum(bool(r["glottocode"]) for r in kept),
            "pointers": sum(bool(r["pointer"]) for r in kept),
            "pointer_disagrees": sum(r["pointer_agrees"] in ("no", "not found") for r in kept),
            "statement_slips": sum(bool(r["statement_slip"]) for r in kept),
            **{f"pointer_{k.replace('-', '_')}": sum(r["pointer_note"].split(":")[0] == k for r in kept
                                                    if r["pointer_agrees"] in ("no", "not found"))
               for k in POINTER_KINDS},
        })
    return rows, summary


ROW_COLUMNS = ["group", "relation", "list", "glottocode", "transcribers", "bib_key", "sources_of_list",
               "author", "year", "title", "marker", "decision", "note", "statement_slip", "in_witness",
               "pointer", "pointer_glottocode", "pointer_agrees", "pointer_note"]
SUMMARY_COLUMNS = ["group", "label", "relation", "witness", "matched", "excluded", "lists", "combined",
                   "without_marker", "with_glottocode", "in_witness", "pointers", "pointer_disagrees",
                   "pointer_granularity", "pointer_identity", "pointer_no_glottocode", "pointer_not_in_version",
                   "pointer_slip", "statement_slips"]


def write_census(rows: list[dict[str, str]], summary: list[dict[str, Any]], out_dir: str | Path) -> list[Path]:
    out_dir = Path(out_dir)
    paths = []
    for name, data, cols in (("lists.csv", rows, ROW_COLUMNS), ("summary.csv", summary, SUMMARY_COLUMNS)):
        p = out_dir / name
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
        paths.append(p)
    return paths


def totals(groups: list[dict[str, Any]]) -> dict[str, int]:
    """Lists counted by relation type (R1 and R2 are the main figure; R2x and R3 are reported apart)."""
    out: dict[str, int] = defaultdict(int)
    for s in groups:
        out[s["relation"]] += s["lists"]
    return dict(out)
