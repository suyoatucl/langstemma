"""The archetype sample: loci to check against the printed source (protocol step P8).

``build_sample`` chooses the loci:

- required: every locus that a row of the apparatus marks ``to check``,
  and loci named in the case file (``archetype.include``);
- control: for each doculect, loci where every collation agrees (all
  rows automatic), on pages that the required loci already need, so the
  reviewer opens no extra page. They show whether the witnesses share
  readings that differ from the book. Controls are drawn once: a later
  export (a second round) keeps every locus already listed and adds only
  new required loci.

``export_sample`` writes a workbook to fill in, in Chinese or English
(``lang``), and the CSV that the ``archetype`` reader takes (readings
already entered are kept); ``import_sample`` reads either language back
into the CSV; ``fill_rows`` copies the book's readings and pages into the
apparatus.

Readings are typed as printed. Plain digits become superscript tone
digits; ``-`` between tone digits becomes ``⁻``; ``_`` after a tone value
stands for an underline under it (``*`` there is read as ``_``); ``同A``, ``sameA`` (or ``=A``) copies the
reading of the first witness shown (with ``*`` written ``_``); `` / `` separates forms.
A spreadsheet stores ``=A`` as a formula, so cells are read as typed.
"""

from __future__ import annotations

import csv
import random
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from ..case import Case, SourceReader

SEED = 20261104
SHEET = "原书核对"
# Sheet names, column headings and priority labels of the workbook, by language.
SHEETS = {"zh": ("说明", "原书核对"), "en": ("Instructions", "Check")}
HEADINGS = {
    "zh": {"no": "序号", "priority": "优先级", "page": "页码", "characters": "字形", "reading": "原书读法",
           "notes": "备注", "why": "为什么查", "ids": "行编号"},
    "en": {"no": "No.", "priority": "Priority", "page": "Page", "characters": "Characters",
           "reading": "Reading in the book", "notes": "Notes", "why": "Why check", "ids": "Row ids"},
}
PRIORITY_LABELS = {"zh": {"required": "必查", "control": "对照"}, "en": {"required": "required", "control": "control"}}
CSV_COLUMNS = ["edition", "page", "doculect", "concept", "gloss", "characters", "priority", "reading",
               "checked_by", "date", "notes", "why", "apparatus_ids"]
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


@dataclass
class SampleLocus:
    doculect: str
    concept: str
    gloss: str = ""
    priority: str = "required"  # required or control
    page: str = ""
    characters: str = ""
    why: list[str] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)
    shown: dict[str, str] = field(default_factory=dict)  # node -> reading
    reading: str = ""
    notes: str = ""
    checked_by: str = ""
    date: str = ""


def _norm_name(s: str) -> str:
    return s.replace("_", "").replace(" ", "").lower()


def page_index(case: Case, reader: SourceReader) -> dict[tuple[str, str], tuple[str, str]]:
    """(case doculect, case concept) -> (page, characters), from the table named in ``archetype.pages``.

    With a ``gloss`` column named in the spec, pages are also indexed by
    ``(doculect, "gloss:<gloss>")``: the table may give older concept ids
    than the witness (``lookup_page`` falls back on the gloss).
    """
    spec = (case.archetype or {}).get("pages")
    if not spec:
        return {}
    src = case.sources[spec["source"]]
    path = reader.witness_root(src) / spec["path"]
    own_to_case = {_norm_name(k): v for k, v in case.doculect_map(spec["source"]).items()}
    xwalk = case.concept_crosswalk.get(spec["source"], {})
    out: dict[tuple[str, str], tuple[str, str]] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t" if path.suffix == ".tsv" else ","):
            doc = own_to_case.get(_norm_name(r.get(spec["doculect"], "")))
            concept = r.get(spec["concept"], "")
            if not doc or not concept or not r.get(spec["page"]):
                continue
            key = (doc, xwalk.get(concept, concept))
            value = (r[spec["page"]], r.get(spec.get("characters", ""), "") or "")
            out.setdefault(key, value)
            if spec.get("gloss") and r.get(spec["gloss"]):
                out.setdefault((doc, _gloss_key(r[spec["gloss"]])), value)
    return out


def _gloss_key(gloss: str) -> str:
    return "gloss:" + gloss.strip().lstrip("*").strip().lower()


def lookup_page(pages: dict[tuple[str, str], tuple[str, str]], doculect: str, concept: str,
                gloss: str = "") -> tuple[str, str]:
    """(page, characters) of a locus: by concept id, else by gloss; ("", "") if neither is known."""
    return pages.get((doculect, concept)) or (pages.get((doculect, _gloss_key(gloss))) if gloss else None) \
        or ("", "")


def _nodes(case: Case) -> dict[str, tuple[str, str]]:
    """Collation id -> (upstream node, downstream node)."""
    return {c.id: (f"{c.upstream.source}:{c.upstream.layer}", f"{c.downstream.source}:{c.downstream.layer}")
            for c in case.collations}


def build_sample(case: Case, rows: list[dict[str, str]], pages: dict[tuple[str, str], tuple[str, str]],
                 seed: int = SEED, draw_controls: bool = True) -> list[SampleLocus]:
    """Choose the loci to check. ``draw_controls=False`` adds no control loci (a later round)."""
    cfg = case.archetype or {}
    nodes = _nodes(case)
    by_locus: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by_locus[(r["doculect"], r["concept"])].append(r)

    def locus(key: tuple[str, str], priority: str) -> SampleLocus:
        rs = by_locus.get(key, [])
        s = SampleLocus(key[0], key[1], next((r["gloss"] for r in rs if r["gloss"]), ""), priority)
        s.page, s.characters = lookup_page(pages, key[0], key[1], s.gloss)
        for r in rs:
            up, down = nodes.get(r["collation"], ("", ""))
            if r["upstream"]:
                s.shown.setdefault(up, r["upstream"])
            if r["downstream"]:
                s.shown.setdefault(down, r["downstream"])
        return s

    chosen: dict[tuple[str, str], SampleLocus] = {}
    for key, rs in sorted(by_locus.items()):
        flagged = [r for r in rs if r["archetype_page"].endswith("to check")]
        if flagged:
            s = chosen.setdefault(key, locus(key, "required"))
            for r in flagged:
                s.ids.append(r["id"])
                s.why.append(f"{r['type']}: {r['rationale'][:150]}")
    for inc in cfg.get("include") or []:
        key = (str(inc["doculect"]), str(inc["concept"]))
        s = chosen.setdefault(key, locus(key, "required"))
        s.why.append(str(inc.get("note", "")))
    control = cfg.get("control") or {}
    per = int(control.get("per_doculect", 0)) if draw_controls else 0
    need = control.get("from")
    if per:
        required_pages = {s.page for s in chosen.values() if s.page}
        rng = random.Random(seed)
        for doc in [d["id"] for d in case.doculects]:
            cands = [k for k, rs in by_locus.items()
                     if k[0] == doc and k not in chosen and all(r["status"] == "auto" for r in rs)
                     and (need is None or any(r["collation"] == need for r in rs))]
            same_page = sorted(k for k in cands if pages.get(k, ("", ""))[0] in required_pages)
            pool = same_page or sorted(cands)
            for key in rng.sample(pool, min(per, len(pool))):
                s = locus(key, "control")
                s.why.append("Control: all collations agree here; checks for readings shared against the book.")
                chosen[key] = s
    return sorted(chosen.values(), key=lambda s: (int(s.page) if s.page.isdigit() else 10 ** 6, s.page,
                                                   s.doculect, s.concept))


# ----- reading the CSV ----------------------------------------------------

def read_sample_csv(path: str | Path) -> dict[tuple[str, str], dict[str, Any]]:
    """(doculect, concept) -> {readings, page, notes, checked_by, date, ...} from the archetype CSV."""
    path = Path(path)
    out: dict[tuple[str, str], dict[str, Any]] = {}
    if not path.exists():
        return out
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = (r["doculect"], r["concept"])
            e = out.setdefault(key, {**r, "readings": []})
            if r.get("reading", "").strip():
                e["readings"].append(r["reading"].strip())
    return out


def normalise_reading(text: str, a_reading: str = "") -> list[str]:
    """Readings as typed -> readings in the notation of the CSV (see the module docstring)."""
    t = unicodedata.normalize("NFC", text.strip())
    if not t:
        return []
    if re.fullmatch(r"[=＝]\s*A|同\s*A?|same\s*(?:as\s*)?A", t, flags=re.IGNORECASE):
        t = a_reading.replace("*", "_")
    out = []
    for part in re.split(r"\s*(?:/|／|；|;)\s*", t):
        if not part:
            continue
        part = part.translate(SUPERSCRIPT)
        part = re.sub(r"(?<=[⁰¹²³⁴⁵⁶⁷⁸⁹])-(?=[⁰¹²³⁴⁵⁶⁷⁸⁹])", "⁻", part)
        part = re.sub(r"(?<=[⁰¹²³⁴⁵⁶⁷⁸⁹])\*", "_", part)  # a witness's * for the underline, typed as is
        out.append(unicodedata.normalize("NFC", part))
    return out


def _csv_rows(sample: Iterable[SampleLocus], edition: str) -> list[dict[str, str]]:
    rows = []
    for s in sample:
        base = {"edition": edition, "page": s.page, "doculect": s.doculect, "concept": s.concept, "gloss": s.gloss,
                "characters": s.characters, "priority": s.priority, "checked_by": s.checked_by, "date": s.date,
                "notes": s.notes, "why": " | ".join(w for w in s.why if w), "apparatus_ids": " ".join(s.ids)}
        readings = [x.strip() for x in s.reading.split(" / ") if x.strip()] or [""]
        for reading in readings:
            rows.append({**base, "reading": reading})
    return rows


def write_sample_csv(sample: Iterable[SampleLocus], path: str | Path, edition: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(_csv_rows(sample, edition))


def keep_entered(sample: list[SampleLocus], existing: dict[tuple[str, str], dict[str, Any]]) -> list[SampleLocus]:
    """Carry readings already in the CSV into a new sample; keep every locus listed before.

    A locus that is no longer chosen (its rows were checked or recoded)
    stays in the list with its old priority, so the list only grows. A
    locus already checked keeps the reasons and row ids recorded when it
    was listed: they are part of the record of the check.
    """
    keys = {(s.doculect, s.concept) for s in sample}
    for s in sample:
        e = existing.get((s.doculect, s.concept))
        if e:
            s.reading = " / ".join(e["readings"])
            s.notes, s.checked_by, s.date = e.get("notes", ""), e.get("checked_by", ""), e.get("date", "")
            if e.get("page") and e["readings"]:
                s.page = e["page"]
            if e["readings"]:
                s.why = [x for x in (e.get("why") or "").split(" | ") if x] or s.why
                s.ids = (e.get("apparatus_ids") or "").split() or s.ids
    for key, e in existing.items():
        if key not in keys:
            s = SampleLocus(key[0], key[1], e.get("gloss", ""), e.get("priority", "required"), e.get("page", ""),
                            e.get("characters", ""), [e.get("why", "")], (e.get("apparatus_ids") or "").split())
            s.reading = " / ".join(e["readings"])
            s.notes, s.checked_by, s.date = e.get("notes", ""), e.get("checked_by", ""), e.get("date", "")
            sample.append(s)
    return sample


# ----- the workbook -----------------------------------------------------------

INSTRUCTIONS = [
    "原书核对清单（祖本抽样，规程第 P8 步）。每行是一个位置：一个方言点的一个概念。",
    "优先级：'必查' 是第一遍编码中标为 to check 的位置，以及案例文件点名的位置；'对照' 是同一页上、各传本读法一致的位置，用来检查它们是否共有与原书不同的读法，可选。",
    "在 '原书读法' 一列照原书转录：",
    "  调值可用普通数字，导回时转为上标；调值下有短横时，在数字后加 _（如 pʰaʔ32_）；",
    "  连读变调照原书写，本调与变调之间用 - 连接（如 213-21）；",
    "  原书与 A 栏（liusinitic）完全相同时，可只写 同A（A 栏中的 * 即原书的短横）。不要写 =A，电子表格会把它当作公式；",
    "  一个位置有几个形式时，用 / 分开；",
    "  页码与原书不符时，直接改 '页码' 一列；查不到或有疑问时，在 '备注' 写明，原书读法留空。",
    "只记页码和简短读法，不放扫描页或截图。",
    "导回：langstemma archetype import <案例> <本文件> --reviewer <姓名>；再运行 langstemma apparatus <案例>，原书读法与页码会填入校勘记。",
]

INSTRUCTIONS_EN = [
    "Checklist of the printed source (the archetype sample, protocol step P8). Each row is a locus: one concept in one variety.",
    "Priority: 'required' marks the loci that the first pass of coding marked 'to check', and the loci named in the case file; 'control' marks loci on the same pages where all witnesses agree, to see whether they share a reading that differs from the book. Controls are optional.",
    "Copy the reading of the book into the column 'Reading in the book':",
    "  tone values may be typed as plain digits, which the import turns into superscripts; for a short bar under a tone value, add _ after the digits (for example pʰaʔ32_);",
    "  write tone sandhi as the book does, with - between the citation value and the sandhi value (for example 213-21);",
    "  if the book has exactly the reading of column A (liusinitic), you may write sameA (the * in column A is the book's short bar). Do not write =A: a spreadsheet takes it for a formula;",
    "  separate several forms of one locus with /;",
    "  if the page does not match the book, correct the column 'Page'; if the reading cannot be found or is doubtful, say so in 'Notes' and leave the reading empty.",
    "Record page numbers and short readings only; do not add scans or screenshots.",
    "To import: langstemma archetype import <case> <this file> --reviewer <name>; then run langstemma apparatus <case>, which copies the readings and pages into the apparatus.",
]


def export_sample(sample: list[SampleLocus], path: str | Path, shown: list[str], lang: str = "zh") -> dict[str, int]:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    h, labels = HEADINGS[lang], PRIORITY_LABELS[lang]
    wb = Workbook()
    ws = wb.active
    ws.title = SHEETS[lang][0]
    for line in INSTRUCTIONS if lang == "zh" else INSTRUCTIONS_EN:
        ws.append([line])
    ws.column_dimensions["A"].width = 130
    sh = wb.create_sheet(SHEETS[lang][1])
    header = ([h["no"], h["priority"], h["page"], "doculect", "concept", "gloss", h["characters"]] + shown +
              [h["reading"], h["notes"], h["why"], h["ids"]])
    sh.append(header)
    grey = PatternFill("solid", fgColor="EEEEEE")
    for c in sh[1]:
        c.font = Font(bold=True)
    for n, s in enumerate(sample, 1):
        sh.append([n, labels[s.priority], s.page, s.doculect, s.concept, s.gloss,
                   s.characters] + [s.shown.get(x, "") for x in shown] +
                  [s.reading, s.notes, " | ".join(w for w in s.why if w), " ".join(s.ids)])
    fill_cols = {header.index(h["reading"]) + 1, header.index(h["notes"]) + 1, header.index(h["page"]) + 1}
    for row in sh.iter_rows(min_row=2):
        for c in row:
            if c.column not in fill_cols:
                c.fill = grey
            c.alignment = Alignment(vertical="top", wrap_text=c.column == header.index(h["why"]) + 1)
    widths = [5, 6, 6, 10, 8, 14, 10] + [24] * len(shown) + [26, 24, 70, 40]
    for i, w in enumerate(widths, 1):
        sh.column_dimensions[sh.cell(row=1, column=i).column_letter].width = w
    sh.freeze_panes = "H2"
    sh.auto_filter.ref = sh.dimensions
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"required": sum(s.priority == "required" for s in sample),
            "control": sum(s.priority == "control" for s in sample),
            "pages": len({s.page for s in sample if s.page})}


def import_sample(path: str | Path, existing: list[SampleLocus], reviewer: str, date: str,
                  a_node: str | None) -> tuple[list[SampleLocus], int]:
    """Read the filled workbook, in Chinese or English; return the updated sample and the number of loci with readings."""
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True)  # as typed: a cell "=A" holds the formula text
    sheet = next((s for s in (SHEETS["zh"][1], SHEETS["en"][1]) if s in wb.sheetnames), None)
    if sheet is None:
        raise ValueError(f"{path}: no sheet named {SHEETS['zh'][1]!r} or {SHEETS['en'][1]!r}")
    sh = wb[sheet]
    it = sh.iter_rows(values_only=True)
    header = [str(h) if h is not None else "" for h in next(it)]
    col = {h: i for i, h in enumerate(header)}
    for headings in HEADINGS.values():  # the Chinese headings serve as the keys below
        for key, name in headings.items():
            if name in col:
                col[HEADINGS["zh"][key]] = col[name]
    by_key = {(s.doculect, s.concept): s for s in existing}
    filled = 0
    for row in it:
        if row is None or row[col["doculect"]] in (None, ""):
            continue
        key = (str(row[col["doculect"]]), str(row[col["concept"]]))
        s = by_key.get(key)
        if s is None:
            continue
        typed = "" if row[col["原书读法"]] is None else str(row[col["原书读法"]])
        a_reading = "" if a_node is None or a_node not in col or row[col[a_node]] is None else str(row[col[a_node]])
        readings = normalise_reading(typed, a_reading)
        page = "" if row[col["页码"]] is None else str(row[col["页码"]]).strip()
        note = "" if row[col["备注"]] is None else str(row[col["备注"]]).strip()
        if readings and " / ".join(readings) != s.reading:
            s.reading = " / ".join(readings)
            s.checked_by, s.date = reviewer, date
        if page:
            s.page = page
        s.notes = note
        filled += bool(s.reading)
    return existing, filled


def sample_from_csv(path: str | Path) -> list[SampleLocus]:
    out = []
    for key, e in read_sample_csv(path).items():
        s = SampleLocus(key[0], key[1], e.get("gloss", ""), e.get("priority", "required"), e.get("page", ""),
                        e.get("characters", ""), [x for x in (e.get("why") or "").split(" | ") if x],
                        (e.get("apparatus_ids") or "").split())
        s.reading = " / ".join(e["readings"])
        s.notes, s.checked_by, s.date = e.get("notes", ""), e.get("checked_by", ""), e.get("date", "")
        out.append(s)
    return out


def fill_rows(rows: list[dict[str, str]], existing: dict[tuple[str, str], dict[str, Any]],
              pages: dict[tuple[str, str], tuple[str, str]] | None = None) -> int:
    """Give every row its page and, where the locus was checked, the book's reading; return rows checked.

    ``archetype_page`` holds the expected page (from the table named in the
    case file), written ``p. 32``. A row that still needs a check against the
    book has the mark ``p. 32; to check``: a row the coder marked ``to check``,
    or any row at a locus of the sample that has no reading yet. A page
    corrected by the reviewer in the sample replaces the expected one.
    """
    n = 0
    for r in rows:
        key = (r["doculect"], r["concept"])
        e = existing.get(key)
        checked = bool(e and e["readings"])
        page = (e.get("page") if checked else "") or lookup_page(pages or {}, *key, r.get("gloss", ""))[0]
        to_check = (r["archetype_page"].endswith("to check") or e is not None) and not checked
        if page:
            r["archetype_page"] = f"p. {page}" + ("; to check" if to_check else "")
        if checked:
            if not r["archetype_reading"]:
                r["archetype_reading"] = " / ".join(e["readings"])
            n += 1
    return n
