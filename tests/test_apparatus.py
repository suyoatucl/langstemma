"""Pre-coding, apparatus rows, first pass, review log and workbook."""

import csv

import pytest

from conftest import SOUNDS
from langstemma.apparatus.build import (
    apply_review_log, merge_first_pass, read_csv, rows_from_precoded, write_csv,
)
from langstemma.apparatus.schema import COLUMNS
from langstemma.case import SourceReader
from langstemma.collate.precode import precode


@pytest.fixture
def coded(toy):
    case, lock, cache = toy
    items = precode(case, case.collation("a-b"), SourceReader(case, lock, cache), SOUNDS)
    return case, {p.locus.concept: p for p in items}, items


def test_precodes(coded):
    _, by, _ = coded
    assert by["948"].precode == "designed" and "TD" in by["948"].flags
    assert not any(f.startswith("SM:") for f in by["948"].flags)  # ʂ (S) and s (s) stay apart
    assert by["1202"].precode == "habit" and by["1202"].rules == ["ɑ>a"]
    assert by["671"].precode == "misplaced" and by["671"].other_concept == "948"
    assert by["1585"].precode == "residual"
    assert by["1040"].precode == "identical"  # no tone, no merger


def test_rows_first_pass_and_review_log(coded, tmp_path):
    case, _, items = coded
    rows = rows_from_precoded(case.id, "a-b", "asjpcode-forward@0.1.1", items)
    by = {r["concept"]: r for r in rows}
    assert by["948"]["type"] == "TD" and by["948"]["status"] == "auto"
    assert by["671"]["type"] == "MP" and by["671"]["status"] == "pending"
    assert "WATER" in by["671"]["rationale"]
    rid = by["1585"]["id"]
    assert rid == "toy:a-b:beijing:1585"
    unused = merge_first_pass(rows, {rid: {"type": "TY", "rationale": "One vowel short.", "coder": "C",
                                           "coded_on": "2026-11-04"}, "toy:a-b:beijing:9999": {"type": "LX"}})
    assert unused == ["toy:a-b:beijing:9999"]
    assert by["1585"]["type"] == "TY" and by["1585"]["cause"] == "error" and by["1585"]["status"] == "first-pass"
    missing = apply_review_log(rows, [
        {"id": rid, "field": "type", "old": "TY", "new": "LX", "reviewer": "S", "date": "2026-11-10", "note": ""},
        {"id": rid, "field": "status", "old": "first-pass", "new": "changed", "reviewer": "S", "date": "2026-11-10",
         "note": ""},
        {"id": "nope", "field": "type", "old": "", "new": "", "reviewer": "S", "date": "", "note": ""}])
    assert missing == ["nope"]
    assert by["1585"]["type"] == "LX" and by["1585"]["reviewer"] == "S"
    path = tmp_path / "apparatus.csv"
    write_csv(rows, path)
    assert open(path, encoding="utf-8").readline().strip().split(",") == COLUMNS
    assert read_csv(path)[0]["id"] == rows[0]["id"]


def test_workbook_round_trip(coded, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from langstemma.apparatus.workbook import export_workbook, import_workbook, set_convention_status

    case, _, items = coded
    rows = rows_from_precoded(case.id, "a-b", "asjpcode-forward@0.1.1", items)
    for r in rows:
        if r["status"] == "pending":
            r["status"] = "first-pass"
    conv = case.directory / "scribes" / "habits.yaml"
    path = tmp_path / "review.xlsx"
    counts = export_workbook(rows, path, [conv])
    assert counts == {"review": 2, "sample": 3, "conventions": 2}

    wb = openpyxl.load_workbook(path)
    sh = wb["需复核"]
    header = [c.value for c in sh[1]]
    col = {h: i + 1 for i, h in enumerate(header)}
    for row in range(2, sh.max_row + 1):
        if sh.cell(row=row, column=col["id"]).value.endswith(":1585"):
            sh.cell(row=row, column=col["decision"]).value = "change"
            sh.cell(row=row, column=col["new_type"]).value = "TY"
            sh.cell(row=row, column=col["archetype_page_new"]).value = "p. 12"
        else:
            sh.cell(row=row, column=col["decision"]).value = "accept"
    wb["习惯规则"]["J2"] = "accepted"
    wb.save(path)

    log, conventions = import_workbook(path, rows, "A. Reviewer", "2026-11-10")
    fields = {(e["id"].split(":")[-1], e["field"]): e["new"] for e in log}
    assert fields[("1585", "type")] == "TY" and fields[("1585", "status")] == "changed"
    assert fields[("1585", "archetype_page")] == "p. 12"
    assert fields[("671", "status")] == "reviewed"
    assert conventions == [("habits.yaml", "overrides", 0, "accepted", "")]
    assert set_convention_status(conv, "overrides", 0, "accepted", "A. Reviewer", "2026-11-10") is True
    assert set_convention_status(conv, "overrides", 0, "accepted", "A. Reviewer", "2026-11-11") is False  # already so
    text = conv.read_text(encoding="utf-8")
    assert text.startswith("# toy conventions") and "status: accepted" in text and "A. Reviewer, 2026-11-10" in text


def test_text_scribe_collation_is_precoded_from_its_rules(toy):
    from langstemma.case import Collation, LayerRef

    case, lock, cache = toy
    (case.directory / "scribes" / "a-segments.yaml").write_text(
        'kind: text\nid: a-segments\nversion: "1"\nrules:\n'
        '  - {id: aspiration, regex: "ʰ", out: "", type: NT}\n', encoding="utf-8")
    col = Collation(id="a-layers", upstream=LayerRef("a", "Form"), downstream=LayerRef("a", "Segments"),
                    scribe={"text": "scribes/a-segments.yaml"})
    by = {p.locus.concept: p for p in precode(case, col, SourceReader(case, lock, cache), SOUNDS)}
    assert by["948"].precode == "identical" and by["948"].flags == []  # no SG flag for a text scribe
    assert by["1040"].precode == "designed" and by["1040"].flags == ["NT"] and by["1040"].rules == ["aspiration"]
    rows = {r["concept"]: r for r in rows_from_precoded(case.id, "a-layers", "a-segments@1", by.values())}
    assert rows["1040"]["type"] == "NT" and "aspiration" in rows["1040"]["rationale"]


def test_alignment_table(toy, tmp_path):
    from langstemma.apparatus.alignment import alignment_table, write_alignment

    case, lock, cache = toy
    nodes, rows, skipped = alignment_table(case, SourceReader(case, lock, cache), SOUNDS)
    assert nodes == ["a:Segments", "b:Form"] and skipped == []
    classes = {r.concept: (r.classes["a:Segments"], r.classes["b:Form"]) for r in rows}
    assert classes == {"948": ("A", "A"), "1585": ("A", "B"), "671": ("A", "B"), "1202": ("A", "A"),
                       "1040": ("A", "A")}
    paths = write_alignment(case.id, nodes, rows, tmp_path)
    nexus = paths[2].read_text(encoding="utf-8")
    assert "NTAX=2 NCHAR=5" in nexus and "'b:Form'" in nexus
    header = paths[0].read_text(encoding="utf-8").splitlines()[0].split("\t")
    assert header == ["id", "doculect", "concept", "gloss", "a:Segments", "b:Form"]


def test_second_pass_keeps_prior_type_and_departs(coded):
    case, _, items = coded
    rows = rows_from_precoded(case.id, "a-b", "x", items)
    by = {r["concept"]: r for r in rows}
    merge_first_pass(rows, {by["1585"]["id"]: {"type": "TY"}, by["671"]["id"]: {"type": "MP"}})
    unused = merge_first_pass(rows, {
        by["1585"]["id"]: {"type": "CV", "greg": "substantive", "departs": "upstream", "basis": "archetype"},
        by["948"]["id"]: {"type": "TD", "departs": "downstream", "status": "first-pass"}},
        status="revised", keep_prior=True)
    assert unused == []
    r = by["1585"]
    assert (r["status"], r["prior_type"], r["type"]) == ("revised", "TY", "CV")
    assert (r["greg"], r["cause"], r["departs"]) == ("substantive", "habit", "upstream")
    assert by["948"]["prior_type"] == "" and by["948"]["status"] == "first-pass"  # was automatic: no prior type
    assert by["671"]["status"] == "first-pass" and by["671"]["prior_type"] == ""


def test_workbook_second_pass_columns(coded, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from langstemma.apparatus.workbook import EVIDENCE, INPUT, export_workbook, import_workbook

    case, _, items = coded
    rows = rows_from_precoded(case.id, "a-b", "x", items)
    by = {r["concept"]: r for r in rows}
    merge_first_pass(rows, {by["1585"]["id"]: {"type": "TY"}, by["671"]["id"]: {"type": "MP"}})
    merge_first_pass(rows, {by["1585"]["id"]: {"type": "CV", "departs": "upstream"}}, status="revised",
                     keep_prior=True)
    path = tmp_path / "review.xlsx"
    assert export_workbook(rows, path, [])["review"] == 2  # first-pass and revised rows
    wb = openpyxl.load_workbook(path)
    sh = wb["需复核"]
    header = [c.value for c in sh[1]]
    assert header == EVIDENCE + INPUT
    col = {h: i + 1 for i, h in enumerate(header)}
    for row in range(2, sh.max_row + 1):
        if sh.cell(row=row, column=col["id"]).value.endswith(":1585"):
            assert sh.cell(row=row, column=col["prior_type"]).value == "TY"
            assert sh.cell(row=row, column=col["departs"]).value == "upstream"
            sh.cell(row=row, column=col["decision"]).value = "change"
            sh.cell(row=row, column=col["new_type"]).value = "TY"
            sh.cell(row=row, column=col["new_departs"]).value = "both"
            sh.cell(row=row, column=col["archetype_reading_new"]).value = "ʂuei⁵¹"
    codes = [r[0] for r in wb["代码"].iter_rows(values_only=True)]
    assert codes[0].startswith("一、") and "EM" in codes and "upstream" in codes
    wb.save(path)
    log, _ = import_workbook(path, rows, "A. Reviewer", "2026-11-17")
    fields = {e["field"]: e for e in log}
    assert fields["type"]["new"] == "TY" and fields["departs"]["new"] == "both"
    assert fields["cause"]["new"] == "error" and fields["cause"]["note"] == "default of TY"
    # a new type logs all five facets, even one that does not change (form in CV and TY)
    assert fields["level"]["new"] == "form" and fields["level"]["note"] == "default of TY"
    assert fields["archetype_reading"]["new"] == "ʂuei⁵¹" and fields["status"]["new"] == "changed"

    # importing the same workbook again, after the log is applied, logs nothing
    apply_review_log(rows, log)
    assert import_workbook(path, rows, "A. Reviewer", "2026-11-17")[0] == []

    # the English copy keeps every entry and reads back the same
    from langstemma.apparatus.workbook import SHEETS, translate_workbook
    rows_again = rows_from_precoded(case.id, "a-b", "x", items)
    merge_first_pass(rows_again, {by["1585"]["id"]: {"type": "TY"}, by["671"]["id"]: {"type": "MP"}})
    merge_first_pass(rows_again, {by["1585"]["id"]: {"type": "CV", "departs": "upstream"}}, status="revised",
                     keep_prior=True)
    en = tmp_path / "review-en.xlsx"
    assert translate_workbook(path, en) == list(SHEETS["zh"].values())
    wb_en = openpyxl.load_workbook(en)
    assert wb_en.sheetnames == list(SHEETS["en"].values())
    assert wb_en["Instructions"]["A1"].value == "langstemma review workbook"
    assert [c.value for c in wb_en["Review"][1]] == header
    codes_en = [r for r in wb_en["Codes"].iter_rows(values_only=True)]
    assert codes_en[1][:2] == ("Code", "Name") and any(r[0] == "EM" for r in codes_en)
    assert not any("\u4e00" <= ch <= "\u9fff" for r in codes_en for v in r if isinstance(v, str) for ch in v
                   if r[0] not in ("SM", "NT", "CV", "IN", "LX", "SL", "MO", "MP", "TY", "EM", "UL", "TD", "TS"))
    assert import_workbook(en, rows_again, "A. Reviewer", "2026-11-17")[0] == log

    # a workbook exported before the second pass had archetype_reading as an input column
    old = openpyxl.Workbook()
    sh = old.active
    sh.title = "需复核"
    sh.append(["id", "decision", "archetype_reading"])
    sh.append([by["671"]["id"], "", "tɕʰy"])
    old.save(tmp_path / "old.xlsx")
    log, _ = import_workbook(tmp_path / "old.xlsx", rows, "A. Reviewer", "2026-11-17")
    assert [(e["field"], e["new"]) for e in log] == [("archetype_reading", "tɕʰy")]
