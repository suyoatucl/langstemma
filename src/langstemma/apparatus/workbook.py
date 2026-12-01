"""The review workbook: export the apparatus for review, import decisions.

The workbook (XLSX) has five sheets (Chinese name / English name):

- 说明 / Instructions: how to fill in the workbook;
- 需复核 / Review: every row coded by hand (first pass, revised after the
  check against the printed source, or queried);
- 抽查 / Sample: a stratified sample of the rows coded automatically;
- 习惯规则 / Conventions: the transcriber's conventions, with their status;
- 代码 / Codes: every code, facet, pre-code, flag, status and decision,
  explained (``codebook.py``; the full definitions are in
  docs/typology.md).

``export_workbook`` writes the Chinese workbook by default and the English
one with ``lang="en"``. ``translate_workbook`` turns a filled Chinese
workbook into an English one: it renames the sheets and rewrites the
instructions and the code sheet, and leaves every other cell as it is.

Grey columns are evidence and are not read back. The reviewer fills the
white columns. ``import_workbook`` reads either language and turns the
filled columns into entries of ``review-log.csv``, and updates the status
of conventions; rebuilding the apparatus then replays the log. When the
reviewer changes a type, all five facets are logged, so the log does not
depend on the row as it stood at import. Importing the same workbook
again logs nothing new. Workbooks exported before the second pass (with
``archetype_reading`` as an input column) can still be read.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import defaultdict
from pathlib import Path

import yaml

from . import codebook as cb
from .schema import DEPARTS, FACETS, TYPES

EVIDENCE = ["id", "status", "doculect", "gloss", "upstream", "expected", "downstream", "archetype_reading",
            "archetype_page", "similarity", "precode", "flags", "rules", "prior_type", "type", "level", "greg",
            "cause", "reversible", "weight", "departs", "rationale"]
INPUT = ["decision", "new_type", "new_level", "new_greg", "new_cause", "new_reversible", "new_weight",
         "new_departs", "archetype_reading_new", "archetype_page_new", "note"]
REVIEWED_STATUSES = ("first-pass", "revised", "query")
SHEETS = {
    "zh": {"instructions": "说明", "review": "需复核", "sample": "抽查", "conventions": "习惯规则", "codes": "代码"},
    "en": {"instructions": "Instructions", "review": "Review", "sample": "Sample", "conventions": "Conventions",
           "codes": "Codes"},
}
DECISIONS = ["accept", "change", "query"]
CONVENTION_DECISIONS = ["accepted", "rejected", "candidate", "proposed"]
SAMPLE_SHARE = 0.10
SAMPLE_SEED = 20261104

INSTRUCTIONS = [
    "langstemma 校勘记复核本",
    "",
    "一、各工作表",
    "  需复核：状态为 first-pass（第一遍编码）、revised（原书核对后修订）或 query（待讨论）的全部条目，请逐条复核。",
    "  抽查：自动编码条目的分层抽样（按对校、方言点和预编码分层，每层约 10%，至少 1 条）。",
    "  习惯规则：转写者的习惯规则。candidate 为候选（当前已在使用），proposed 为新提议（尚未使用）。",
    "  代码：全部类型代码、分面、偏离方、预编码、标记、状态和复核决定的中文说明。英文定义见 docs/typology.md。",
    "",
    "二、各列",
    "  灰色列是证据，不会被读回，请不要修改。白色列由你填写。",
    "  status：first-pass、revised 或 query。revised 行的 prior_type 是修订前的类型，type 是修订后的类型。",
    "  archetype_reading：原书读法，来自原书核对清单（archetype/sample.csv）；空表示未核。",
    "  archetype_page：预期页码，写作 p. 32。来自 liusinitic 编者记录的页码（raw/words.tsv 的 PAGE 列）；",
    "    你在核对清单中改过的页码优先。仍需查原书的行写作 p. 32; to check。",
    "  departs：偏离原书的一方。upstream 为上游偏离、下游与原书一致；downstream 为下游偏离、上游与原书一致；",
    "    both 为两者都偏离；空为未核原书。liusinitic-asjp 这组对校用 A 代替原书，departs 为 upstream 的行",
    "    是 A 自己的问题，谱系图在\"原书到 ASJP\"这条边上不计这些行。",
    "",
    "三、怎么填",
    "  decision：accept（同意）、change（修改）、query（待讨论）三选一；不填表示尚未复核。",
    "  选 change 时，在 new_type、new_departs 等列中只填要改的项；其余留空。",
    "    改了类型而没有填分面时，分面取新类型的默认值（见代码表）。",
    "  archetype_reading_new 与 archetype_page_new：原书读法或页码需要更正时才填（不上传任何扫描页）。",
    "  note：理由或疑问。",
    "  习惯规则表：decision 填 accepted（接受）、rejected（拒绝）、candidate（暂留候选）或 proposed（退回提议，暂不使用）。",
    "",
    "四、填完以后",
    "  保存文件，交回仓库，运行：",
    "  langstemma review import cases/liu2007 <文件> --reviewer <姓名>",
    "  每一处改动都记入 apparatus/review-log.csv，可以追溯。",
]

INSTRUCTIONS_EN = [
    "langstemma review workbook",
    "",
    "1. Sheets",
    "  Review: every row coded by hand, with the status first-pass (first pass), revised (first pass revised after",
    "    the check against the printed source) or query (to be discussed). Please review each row.",
    "  Sample: a stratified sample of the rows coded automatically (strata: collation, doculect and pre-code;",
    "    about 10 per cent of each stratum, at least one row).",
    "  Conventions: the transcriber's conventions. candidate: in use; proposed: suggested, not yet used.",
    "  Codes: every type, facet, value of departs, pre-code, flag, status and decision, explained.",
    "    Full definitions: docs/typology.md.",
    "",
    "2. Columns",
    "  Grey columns are evidence. They are not read back; please do not edit them. The reviewer fills the white columns.",
    "  status: first-pass, revised or query. In a revised row, prior_type is the type before the revision, type the",
    "    type after it.",
    "  archetype_reading: the reading of the printed source, from the archetype sample (archetype/sample.csv);",
    "    empty if the locus has not been checked.",
    "  archetype_page: the expected page, written p. 32, from the page table named in the case file (in the liu2007",
    "    case, the PAGE column of liusinitic's raw/words.tsv). A page corrected in the archetype sample comes first.",
    "    A row that still needs the printed source reads p. 32; to check.",
    "  departs: which side departs from the printed source. upstream: the upstream departs and the downstream agrees",
    "    with the source; downstream: the downstream departs and the upstream agrees; both: both depart; empty: not",
    "    checked. An edge may be measured through a stand-in for the source (in the liu2007 case, liusinitic-asjp",
    "    uses liusinitic in place of the book). There, a row marked upstream is a fault of the stand-in, and the",
    "    stemma does not count it as a variant of that edge.",
    "",
    "3. How to fill in",
    "  decision: accept, change or query. Leave it empty if the row has not been reviewed.",
    "  With change, fill only what changes in new_type, new_departs and the other new_* columns; leave the rest",
    "    empty. A new type without facets takes the defaults of that type (see Codes).",
    "  archetype_reading_new and archetype_page_new: only to correct the reading or page of the printed source",
    "    (no scans or page images).",
    "  note: reasons or questions.",
    "  Conventions sheet: decision accepted, rejected, candidate (kept as a candidate, in use) or proposed",
    "    (sent back to proposed, not used).",
    "",
    "4. When done",
    "  Save the file and run:",
    "  langstemma review import <case> <file> --reviewer <name>",
    "  Each change is written to apparatus/review-log.csv, so every decision can be traced.",
]


def _sample(rows: list[dict], share: float = SAMPLE_SHARE, seed: int = SAMPLE_SEED) -> list[dict]:
    strata: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for r in rows:
        strata[(r["collation"], r["doculect"], r["precode"])].append(r)
    rng = random.Random(seed)
    out = []
    for key in sorted(strata):
        group = sorted(strata[key], key=lambda r: r["id"])
        k = max(1, round(len(group) * share))
        out += sorted(rng.sample(group, k), key=lambda r: r["id"])
    return out


def _conventions(path: Path) -> list[dict]:
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out = []
    for kind in ("rewrites", "overrides"):
        for i, e in enumerate(d.get(kind) or []):
            what = e.get("rule") or (f"[{e['grapheme']}]" if e.get("grapheme")
                                     else f"{e.get('kind', 'any')} {'+'.join(e.get('all', []))}")
            out.append({"file": path.name, "section": kind, "index": i, "rule": what,
                        "out": e.get("out", ""), "scope": ", ".join(e.get("scope") or ["all"]),
                        "status": e.get("status", "candidate"), "evidence": e.get("evidence", ""),
                        "note": e.get("note", "")})
    return out


def export_workbook(rows: list[dict], path: str | Path, convention_files: list[Path],
                    sample_collations: tuple[str, ...] = (), lang: str = "zh") -> dict[str, int]:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    names = SHEETS[lang]
    grey = PatternFill("solid", fgColor="E7E6E6")
    bold = Font(bold=True)
    wb = Workbook()
    ws = wb.active
    ws.title = names["instructions"]
    for i, line in enumerate(INSTRUCTIONS if lang == "zh" else INSTRUCTIONS_EN, 1):
        ws.cell(row=i, column=1, value=line)
    ws.column_dimensions["A"].width = 100 if lang == "zh" else 120

    def table(title: str, items: list[dict]) -> None:
        sh = wb.create_sheet(title)
        header = EVIDENCE + INPUT
        sh.append(header)
        for c in sh[1]:
            c.font = bold
        for r in items:
            sh.append([r.get(k, "") for k in EVIDENCE] + [""] * len(INPUT))
        n = len(items) + 1
        for col in range(1, len(EVIDENCE) + 1):
            for row in range(2, n + 1):
                sh.cell(row=row, column=col).fill = grey
        widths = {"id": 36, "status": 10, "gloss": 12, "upstream": 26, "expected": 16, "downstream": 18,
                  "archetype_reading": 22, "archetype_page": 16, "rationale": 70, "flags": 18, "rules": 22,
                  "note": 40, "archetype_reading_new": 22, "archetype_page_new": 16}
        for i, name in enumerate(header, 1):
            letter = sh.cell(row=1, column=i).column_letter
            sh.column_dimensions[letter].width = widths.get(name, 11)
            if name in ("rationale", "note"):
                for row in range(2, n + 1):
                    sh.cell(row=row, column=i).alignment = Alignment(wrap_text=True, vertical="top")
        sh.freeze_panes = sh.cell(row=2, column=5)
        sh.auto_filter.ref = f"A1:{sh.cell(row=1, column=len(header)).column_letter}{n}"

        def dropdown(name: str, values: list[str]) -> None:
            col = header.index(name) + 1
            letter = sh.cell(row=1, column=col).column_letter
            dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
            dv.add(f"{letter}2:{letter}{max(n, 2)}")
            sh.add_data_validation(dv)

        dropdown("decision", DECISIONS)
        dropdown("new_type", sorted(TYPES))
        for facet, values in FACETS.items():
            dropdown(f"new_{facet}", values)
        dropdown("new_departs", DEPARTS)

    full = [r for r in rows if r["status"] in REVIEWED_STATUSES]
    auto = [r for r in rows if r["status"] == "auto" and (not sample_collations or r["collation"] in sample_collations)]
    sample = _sample(auto)
    table(names["review"], full)
    table(names["sample"], sample)

    conv = wb.create_sheet(names["conventions"])
    conv_header = ["file", "section", "index", "rule", "out", "scope", "status", "evidence", "note", "decision",
                   "review_note"]
    conv.append(conv_header)
    for c in conv[1]:
        c.font = bold
    items = [c for p in convention_files for c in _conventions(p)]
    for c in items:
        conv.append([c[k] for k in conv_header[:9]] + ["", ""])
    for row in range(2, len(items) + 2):
        for col in range(1, 10):
            conv.cell(row=row, column=col).fill = grey
    dv = DataValidation(type="list", formula1='"' + ",".join(CONVENTION_DECISIONS) + '"', allow_blank=True)
    dv.add(f"J2:J{max(len(items) + 1, 2)}")
    conv.add_data_validation(dv)
    for letter, w in zip("ABCDEFGHIJK", (16, 10, 6, 24, 8, 18, 10, 40, 50, 12, 40)):
        conv.column_dimensions[letter].width = w

    _codes_sheet(wb.create_sheet(names["codes"]), bold, lang)

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"review": len(full), "sample": len(sample), "conventions": len(items)}


def _codes_sheet(sh, bold, lang: str = "zh") -> None:
    """Every code with its name, default facets, meaning and an example from the case."""
    from openpyxl.styles import Alignment

    def heading(text: str) -> None:
        if sh.max_row > 1:
            sh.append([])
        sh.append([text])
        sh.cell(row=sh.max_row, column=1).font = bold

    def header(*names: str) -> None:
        sh.append(list(names))
        for c in sh[sh.max_row]:
            c.font = bold

    if lang == "zh":
        heading("一、类型代码（type）。分面为默认值，可以逐行改。英文定义见 docs/typology.md。")
        header("代码", "中文名", "英文名", "level", "greg", "cause", "reversible", "weight", "含义", "本案例中的例子")
        for code in TYPES:
            zh, meaning, example = cb.TYPES_ZH[code]
            sh.append([code, zh, *TYPES[code], meaning, example])
        heading("二、分面")
        header("分面", "中文名", "说明", "取值", "含义")
        for facet, values in FACETS.items():
            zh, note, meanings = cb.FACETS_ZH[facet]
            for i, v in enumerate(values):
                sh.append([facet if i == 0 else "", zh if i == 0 else "", note if i == 0 else "", v, meanings[v]])
        heading("三、偏离方（departs）：核对原书后，哪一方的读法偏离原书")
        header("取值", "含义")
        for v in DEPARTS + [""]:
            sh.append([v or "（空）", cb.DEPARTS_ZH[v]])
        tables = [("四、预编码（precode）：程序自动判定，不需要复核", "预编码", cb.PRECODES_ZH),
                  ("五、标记（flags）", "标记", cb.FLAGS_ZH), ("六、状态（status）", "状态", cb.STATUSES_ZH),
                  ("七、复核决定（decision）", "决定", cb.DECISIONS_ZH)]
        meaning = "含义"
        widths = (12, 14, 26, 12, 12, 10, 10, 12, 60, 60)
    else:
        heading("1. Types (type). The facets are the defaults; a coder may change them row by row. "
                "Full definitions: docs/typology.md.")
        header("Code", "Name", "level", "greg", "cause", "reversible", "weight", "Meaning", "Example in this case")
        for code in TYPES:
            text, example = cb.TYPES_EN[code]
            sh.append([code, *TYPES[code], text, example])
        heading("2. Facets")
        header("Facet", "Describes", "Value", "Meaning")
        for facet, values in FACETS.items():
            note, meanings = cb.FACETS_EN[facet]
            for i, v in enumerate(values):
                sh.append([facet if i == 0 else "", note if i == 0 else "", v, meanings[v]])
        heading("3. Which side departs from the printed source (departs)")
        header("Value", "Meaning")
        for v in DEPARTS + [""]:
            sh.append([v or "(empty)", cb.DEPARTS_EN[v]])
        tables = [("4. Pre-codes (precode): assigned by the program; not reviewed", "Pre-code", cb.PRECODES_EN),
                  ("5. Flags (flags)", "Flag", cb.FLAGS_EN), ("6. Statuses (status)", "Status", cb.STATUSES_EN),
                  ("7. Review decisions (decision)", "Decision", cb.DECISIONS_EN)]
        meaning = "Meaning"
        widths = (12, 30, 12, 12, 10, 10, 12, 60, 60)
    for title, first, entries in tables:
        heading(title)
        header(first, meaning)
        for k, v in entries.items():
            sh.append([k, v])
    for i, w in enumerate(widths, 1):
        sh.column_dimensions[sh.cell(row=1, column=i).column_letter].width = w
    for row in sh.iter_rows(min_row=1):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")


def translate_workbook(src: str | Path, dst: str | Path) -> list[str]:
    """Write an English copy of a Chinese workbook, filled or not; return the sheets renamed.

    The sheets are renamed, and the instructions and the code sheet are
    written again in English. Every other cell, including the reviewer's
    entries, is copied as it is.
    """
    from openpyxl import load_workbook
    from openpyxl.styles import Font

    wb = load_workbook(src)
    renamed = []
    for key, name in SHEETS["zh"].items():
        if name in wb.sheetnames:
            wb[name].title = SHEETS["en"][key]
            renamed.append(name)
    ins = wb[SHEETS["en"]["instructions"]]
    ins.delete_rows(1, ins.max_row)
    for i, line in enumerate(INSTRUCTIONS_EN, 1):
        ins.cell(row=i, column=1, value=line)
    ins.column_dimensions["A"].width = 120
    if SHEETS["en"]["codes"] in wb.sheetnames:
        index = wb.sheetnames.index(SHEETS["en"]["codes"])
        wb.remove(wb[SHEETS["en"]["codes"]])
        _codes_sheet(wb.create_sheet(SHEETS["en"]["codes"], index), Font(bold=True), "en")
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    return renamed


def import_workbook(path: str | Path, rows: list[dict], reviewer: str, date: str | None = None
                    ) -> tuple[list[dict], list[tuple[str, str, int, str, str]]]:
    """Read decisions. Return review-log entries and convention decisions
    (file, section, index, new status, note)."""
    from openpyxl import load_workbook

    date = date or dt.date.today().isoformat()
    wb = load_workbook(path, data_only=True)
    by_id = {r["id"]: r for r in rows}
    log: list[dict] = []

    def sheet(key: str):
        for lang in ("zh", "en"):
            if SHEETS[lang][key] in wb.sheetnames:
                return wb[SHEETS[lang][key]]
        return None

    for key in ("review", "sample"):
        sh = sheet(key)
        if sh is None:
            continue
        header = [c.value for c in sh[1]]
        # before the second pass the input column was called archetype_reading
        reading_col = "archetype_reading_new" if "archetype_reading_new" in header else "archetype_reading"
        for values in sh.iter_rows(min_row=2, values_only=True):
            rec = {h: ("" if v is None else str(v).strip()) for h, v in zip(header, values)}
            row = by_id.get(rec.get("id", ""))
            decision = rec.get("decision", "")
            if row is None or not (decision or rec.get(reading_col) or rec.get("archetype_page_new")
                                   or rec.get("note")):
                continue

            def change(field: str, new: str, note: str | None = None, force: bool = False) -> None:
                if new and (force or new != row.get(field, "")):
                    log.append({"id": row["id"], "field": field, "old": row.get(field, ""), "new": new,
                                "reviewer": reviewer, "date": date,
                                "note": rec.get("note", "") if note is None else note})

            if decision == "change":
                new_type = rec.get("new_type", "")
                type_changed = bool(new_type) and new_type != row.get("type")
                change("type", new_type)
                facets = ("level", "greg", "cause", "reversible", "weight")
                defaults = dict(zip(facets, TYPES[new_type][1:])) if new_type in TYPES else {}
                for facet in facets:
                    given = rec.get(f"new_{facet}", "")
                    if given:
                        change(facet, given, force=type_changed)
                    elif type_changed and defaults.get(facet):
                        # all five facets of a new type are logged, whatever the row holds now
                        change(facet, defaults[facet], f"default of {new_type}", force=True)
                change("departs", rec.get("new_departs", ""))
            change("archetype_reading", rec.get(reading_col, ""))
            change("archetype_page", rec.get("archetype_page_new", ""))
            change("review_note", rec.get("note", ""))
            status = {"accept": "reviewed", "change": "changed", "query": "query"}.get(decision)
            if status:
                change("status", status)
    conv: list[tuple[str, str, int, str, str]] = []
    sh = sheet("conventions")
    if sh is not None:
        header = [c.value for c in sh[1]]
        for values in sh.iter_rows(min_row=2, values_only=True):
            rec = {h: ("" if v is None else str(v).strip()) for h, v in zip(header, values)}
            # every decision is returned; set_convention_status leaves a convention that already has it
            if rec.get("decision") in CONVENTION_DECISIONS:
                conv.append((rec["file"], rec["section"], int(rec["index"]), rec["decision"], rec.get("review_note", "")))
    return log, conv


def set_convention_status(path: Path, section: str, index: int, status: str, reviewer: str, date: str,
                          note: str = "") -> bool:
    """Change the status of one convention, keeping the file's header comments.

    Return False, and leave the file as it is, when the convention already
    has this status from a review (importing a workbook again changes nothing).
    """
    text = path.read_text(encoding="utf-8")
    header = []
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            header.append(line)
        else:
            break
    d = yaml.safe_load(text) or {}
    entry = d[section][index]
    if entry.get("status") == status and entry.get("reviewed"):
        return False
    entry["status"] = status
    entry["reviewed"] = f"{reviewer}, {date}" + (f": {note}" if note else "")
    body = yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=100)
    path.write_text("\n".join(header).rstrip() + "\n\n" + body, encoding="utf-8")
    return True
