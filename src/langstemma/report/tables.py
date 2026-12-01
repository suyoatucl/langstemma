"""Tables for a case report: V3, V5 and V8.

``langstemma report CASE`` writes three tables to ``CASE/report/``, each as
CSV and Markdown, from files that other commands wrote:

- **V3, variant types by edge** (``variant-types``): one row per edge of the
  stemma (``stemma/stemma.json``), counting the rows of the apparatus
  (``apparatus/apparatus.csv``) by the cause of their type: design, habit,
  error, choice or unknown. Rows of type NONE count as "no difference". On an
  edge measured through a stand-in layer, rows that the stand-in causes are
  counted apart, as on the stemma. Every row counts once, so the columns add
  up to the loci of the edge.
- **V5, an excerpt of the apparatus** (``apparatus-excerpt``): the loci that
  the case file lists under ``report.excerpt``, written as entries of a
  critical apparatus ("reading siglum] reading siglum (type)"), one entry per
  listed collation, and a table of the readings of each listed layer
  (``apparatus/alignment.tsv``), with the page of the printed source from
  the archetype sample.
- **V8, the visibility audit** (``visibility``): the values of
  ``metrics/visibility.csv``, with the witness labels of the audit file.

V3 is also drawn as a figure (``variant-types.svg`` and ``.png``; see
:mod:`.figure`) when matplotlib is installed. With several cases,
:func:`write_combined` joins the V3 and V8 tables of all of them, and draws
their V3 figure together, for a paper that reports more than one case.
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml

from ..apparatus.schema import FACETS, TYPES, is_variant
from ..case import Case
from ..metrics.core import CRITERIA
from ..stemma.core import stand_in_fault
from .figure import available as figure_available
from .figure import draw_variant_types, figure_rows

CAUSES = list(FACETS["cause"])

V3_COLUMNS = ["case", "edge", "collation", "scribe", "loci", "no_difference", *CAUSES, "variants",
              "stand_in", "types", "stand_in_types", "in_apparatus"]
V5_COLUMNS = ["case", "locus", "doculect", "concept", "page", "entry", "comment"]
V8_COLUMNS = ["case", "witness", "label", *CRITERIA, *(f"{c}_note" for c in CRITERIA)]


class ReportError(ValueError):
    pass


def _read_csv(path: Path, delimiter: str = ",") -> list[dict[str, str]]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def _fmt(counter: Counter) -> str:
    return ", ".join(f"{k} {v}" for k, v in counter.most_common())


def cause_of(row: dict[str, str]) -> str:
    """The cause facet of a row: the coder's value, or the default of its type."""
    cause = row.get("cause") or TYPES.get(row.get("type") or "", ("", "", "", "unknown"))[3]
    return cause if cause in CAUSES else "unknown"


def node_names(spec: dict[str, Any]) -> dict[str, str]:
    """Short names of the stemma nodes: the group's siglum (or id) and the node label."""
    groups = {g["id"]: g for g in spec.get("groups") or []}
    names = {}
    for n in spec.get("nodes") or []:
        g = groups.get(n.get("group"))
        names[n["id"]] = f"{g.get('siglum') or g['id']} {n['label']}" if g else n["label"]
    return names


def variant_types(case: Case, stemma: dict[str, Any], apparatus: list[dict[str, str]]) -> list[dict[str, Any]]:
    """V3: one row per edge of the stemma, the rows of its collation counted by cause."""
    names = node_names(stemma)
    by_collation: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in apparatus:
        by_collation[r["collation"]].append(r)
    out = []
    for e in stemma.get("edges") or []:
        cid = e.get("collation") or ""
        rows = by_collation.get(cid, [])
        sep = " compared with " if e.get("kind") == "comparison" else " → "
        upper = names.get(e["from"], e["from"])
        if e.get("measured_through") == e["from"]:
            upper += " (standing in for the printed source)"
        edge = f"{upper}{sep}{names.get(e['to'], e['to'])}"
        if e.get("measured_through") and e["measured_through"] != e["from"]:
            edge += f" (measured through {names.get(e['measured_through'], e['measured_through'])})"
        m = e.get("measures") or {}
        row: dict[str, Any] = {"case": case.id, "edge": edge, "collation": cid, "scribe": m.get("scribe", ""),
                               "in_apparatus": "yes" if rows else "no"}
        if not rows:
            row["loci"] = m.get("loci", "")
            out.append(row)
            continue
        stand = [r for r in rows if stand_in_fault(r)] if e.get("measured_through") else []
        kept = [r for r in rows if not (e.get("measured_through") and stand_in_fault(r))]
        changed = [r for r in kept if r["type"] != "NONE"]
        row.update(loci=len(rows), no_difference=len(kept) - len(changed),
                   variants=sum(1 for r in kept if is_variant(r)), stand_in=len(stand),
                   types=_fmt(Counter(r["type"] or "uncoded" for r in changed)),
                   stand_in_types=_fmt(Counter(r["type"] or "uncoded" for r in stand)))
        causes = Counter(cause_of(r) for r in changed)
        row.update({c: causes.get(c, 0) for c in CAUSES})
        out.append(row)
    return out


def apparatus_excerpt(case: Case, apparatus: list[dict[str, str]], alignment: list[dict[str, str]],
                      sample: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """V5: entries in the form of a critical apparatus, and the readings of the listed layers.

    Returns the entries, the readings and the column names of the readings table.
    """
    spec = case.report.get("excerpt") or {}
    if not spec:
        return [], [], []
    sigla: dict[str, str] = spec.get("sigla") or {}
    layers: list[str] = spec.get("layers") or []
    collations = [case.collation(c) for c in spec.get("collations") or []]
    rows = {r["id"]: r for r in apparatus}
    aligned = {r["id"]: r for r in alignment}
    pages = {(r["doculect"], r["concept"]): r for r in sample}
    doculects = {d["id"]: d.get("name", d["id"]) for d in case.doculects}
    entries, readings = [], []
    for loc in spec.get("loci") or []:
        doc, con = str(loc["doculect"]), str(loc["concept"])
        a = aligned.get(f"{case.id}:{doc}:{con}")
        if a is None:
            raise ReportError(f"report.excerpt: no locus {doc}/{con} in apparatus/alignment.tsv")
        s = pages.get((doc, con), {})
        gloss = (a.get("gloss") or s.get("gloss") or con).lstrip("*").upper()
        chars = (s.get("characters") or "").replace(" ", "")
        locus = " ".join(x for x in (gloss, chars) if x) + f" ({doculects.get(doc, doc)})"
        parts = []
        for col in collations:
            r = rows.get(f"{case.id}:{col.id}:{doc}:{con}")
            if r is None or r["type"] in ("", "NONE"):
                continue
            up = f"{col.upstream.source}:{col.upstream.layer}"
            down = f"{col.downstream.source}:{col.downstream.layer}"
            su, sd = sigla.get(up, up), sigla.get(down, down)
            code = r["type"]
            if r.get("departs"):
                code += "; departs: " + {"upstream": su, "downstream": sd, "both": f"{su} and {sd}"}[r["departs"]]
            parts.append(f"{r['upstream']} {su}] {r['downstream']} {sd} ({code})")
        page = s.get("page", "")
        entries.append({"case": case.id, "locus": locus, "doculect": doc, "concept": con, "page": page,
                        "entry": " · ".join(parts), "comment": loc.get("comment", "")})
        readings.append({"locus": locus, "page": page, **{sigla.get(l, l): a.get(l, "") for l in layers}})
    return entries, readings, ["locus", "page", *(sigla.get(l, l) for l in layers)]


def visibility_table(case: Case) -> list[dict[str, Any]]:
    """V8: the visibility values of the case's witnesses, with the labels of the audit file."""
    rows = _read_csv(case.directory / "metrics" / "visibility.csv")
    labels: dict[str, str] = {}
    audit = case.metrics.get("visibility")
    if audit and (case.directory / audit).exists():
        d = yaml.safe_load((case.directory / audit).read_text(encoding="utf-8")) or {}
        labels = {wid: str(w.get("label") or wid) for wid, w in (d.get("witnesses") or {}).items()}
    return [{"case": case.id, "witness": r["witness"], "label": labels.get(r["witness"], r["witness"]),
             **{k: r.get(k, "") for k in V8_COLUMNS[3:]}} for r in rows]


def _cell(v: Any) -> str:
    return str(v).replace("|", "\\|").replace("\n", " ")


def markdown_table(rows: Iterable[dict[str, Any]], columns: list[tuple[str, str]]) -> str:
    lines = ["| " + " | ".join(h for _, h in columns) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    lines += ["| " + " | ".join(_cell(r.get(k, "")) for k, _ in columns) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


V3_MD = [("edge", "Edge"), ("loci", "Loci"), ("no_difference", "No difference"), ("design", "Design"),
         ("habit", "Habit"), ("error", "Error"), ("choice", "Choice"), ("unknown", "Unknown"),
         ("variants", "Not explained by the scribe model"), ("stand_in", "Left out: faults of the stand-in")]
V3_NOTE = ("Rows of the apparatus counted by their cause, as coded (the default cause of each type is in "
           "`docs/typology.md`; a coder may set another). Design and habit include the changes that the scribe "
           "model reproduces. \"Not explained by the scribe model\" counts the variants, which also appear in the "
           "cause columns. On an edge measured through a stand-in layer, rows that the stand-in causes are counted "
           "apart, as on the stemma. Each row counts once: the columns from \"No difference\" to \"Unknown\", "
           "with the last column, add up to the loci. An edge whose collation is kept out of the apparatus has no "
           "counts.")
V8_LEGEND = {"transcription": "Transcription system stated", "unencoded": "What is not encoded stated",
             "upstream": "Upstream witness and version stated", "authors": "Printed source and all its authors",
             "licence": "Licence related to the upstream terms", "transformations": "Transformations described"}


def _v3_markdown(title: str, rows: list[dict[str, Any]], with_case: bool = False) -> str:
    cols = ([("case", "Case")] if with_case else []) + V3_MD
    types = ([("case", "Case")] if with_case else []) + [("edge", "Edge"), ("types", "Types (no difference left out)"),
                                                         ("stand_in_types", "Faults of the stand-in")]
    return (f"# {title}\n\n{V3_NOTE}\n\n" + markdown_table(rows, cols) + "\n## Types by edge\n\n"
            + markdown_table([r for r in rows if r.get("in_apparatus") == "yes"], types))


def _v8_markdown(title: str, rows: list[dict[str, Any]], with_case: bool = False) -> str:
    cols = ([("case", "Case")] if with_case else []) + [("label", "Witness")] + [(c, V8_LEGEND[c]) for c in CRITERIA]
    notes = []
    for r in rows:
        notes.append(f"\n### {r['label']}" + (f" ({r['case']})" if with_case else "") + "\n")
        notes += [f"- **{V8_LEGEND[c]}**: {r[c]}. {r.get(f'{c}_note', '')}".rstrip() for c in CRITERIA]
    return (f"# {title}\n\nValues: yes, partial or no (`metrics/visibility.csv`, from the audit in `paratext/`).\n\n"
            + markdown_table(rows, cols) + "\n## Notes\n" + "\n".join(notes) + "\n")


def write_report(case: Case, out_dir: Path | None = None) -> tuple[list[Path], dict[str, list[dict[str, Any]]]]:
    """Write the V3, V5 and V8 tables of a case; return the paths and the rows."""
    out = Path(out_dir) if out_dir else case.directory / "report"
    stemma_path = case.directory / "stemma" / "stemma.json"
    if not stemma_path.exists():
        raise ReportError(f"{stemma_path} not found; run `langstemma stemma` first")
    stemma = json.loads(stemma_path.read_text(encoding="utf-8"))
    apparatus = _read_csv(case.directory / "apparatus" / "apparatus.csv")
    paths: list[Path] = []
    tables: dict[str, list[dict[str, Any]]] = {}

    v3 = variant_types(case, stemma, apparatus)
    tables["variant-types"] = v3
    paths.append(_write_csv(out / "variant-types.csv", v3, V3_COLUMNS))
    (out / "variant-types.md").write_text(_v3_markdown(f"Variant types by edge: {case.title}", v3), encoding="utf-8")
    paths.append(out / "variant-types.md")

    sample_path = case.directory / (case.archetype.get("sample") or "archetype/sample.csv")
    entries, readings, rcols = apparatus_excerpt(case, apparatus,
                                                 _read_csv(case.directory / "apparatus" / "alignment.tsv", "\t"),
                                                 _read_csv(sample_path))
    if entries:
        tables["apparatus-excerpt"] = entries
        paths.append(_write_csv(out / "apparatus-excerpt.csv", entries, V5_COLUMNS))
        legend = case.report.get("excerpt", {}).get("legend") or ""
        md = (f"# Excerpt of the apparatus: {case.title}\n\n"
              "Each entry gives the upstream reading and its siglum, a closing bracket, the downstream reading "
              "and its siglum, and the type of the variant. \"departs\" names the layer whose reading departs "
              "from the printed source at a locus checked against it. Rows of type NONE are left out."
              + (f" {legend}" if legend else "") + "\n\n"
              + markdown_table(entries, [("locus", "Locus"), ("page", "Page"), ("entry", "Apparatus"),
                                         ("comment", "Comment")])
              + "\n## Readings by layer\n\n" + markdown_table(readings, [(c, c.capitalize() if c in ("locus", "page")
                                                                            else c) for c in rcols]))
        (out / "apparatus-excerpt.md").write_text(md, encoding="utf-8")
        paths.append(out / "apparatus-excerpt.md")

    v8 = visibility_table(case)
    if v8:
        tables["visibility"] = v8
        (out / "visibility.md").write_text(_v8_markdown(f"Visibility audit: {case.title}", v8), encoding="utf-8")
        paths.append(out / "visibility.md")

    spec = case.report.get("figure") or {}
    rows = figure_rows(v3, spec)
    tables["figure"] = [{"heading": spec.get("heading") or case.title}] + rows if rows else []
    if rows and figure_available():
        paths += draw_variant_types(rows, out / "variant-types", title=f"Variant types by edge: {case.title}")
    return paths, tables


def write_combined(tables: list[dict[str, list[dict[str, Any]]]], out_dir: Path) -> list[Path]:
    """Join the V3 and V8 tables of several cases, and draw their V3 figure together when matplotlib is installed."""
    out = Path(out_dir)
    entries = [e for t in tables for e in t.get("figure", [])]
    figure = (draw_variant_types(entries, out / "variant-types", formats=("svg", "png", "pdf"))
              if any("heading" not in e for e in entries) and figure_available() else [])
    v3 = [r for t in tables for r in t.get("variant-types", [])]
    v8 = [r for t in tables for r in t.get("visibility", [])]
    paths = [_write_csv(out / "variant-types.csv", v3, V3_COLUMNS)]
    (out / "variant-types.md").write_text(_v3_markdown("Variant types by edge, all cases", v3, True), encoding="utf-8")
    paths.append(out / "variant-types.md")
    if v8:
        paths.append(_write_csv(out / "visibility.csv", v8, V8_COLUMNS))
        (out / "visibility.md").write_text(_v8_markdown("Visibility audit, all cases", v8, True), encoding="utf-8")
        paths.append(out / "visibility.md")
    return paths + figure
