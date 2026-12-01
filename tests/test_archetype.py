"""The archetype sample: choosing loci, the workbook round trip, and the collation from the book."""

import pytest
import yaml

from conftest import SOUNDS
from langstemma.apparatus import archetype as arch
from langstemma.apparatus.build import merge_first_pass, rows_from_precoded
from langstemma.case import SourceReader, load_case
from langstemma.collate.precode import precode
from langstemma.collate.project import compare


def test_normalise_reading():
    assert arch.normalise_reading("pʰaʔ32_") == ["pʰaʔ³²_"]
    assert arch.normalise_reading("ər213-21 tuo0") == ["ər²¹³⁻²¹ tuo⁰"]
    assert arch.normalise_reading("同A", "pʰaʔ³²*") == ["pʰaʔ³²_"]
    assert arch.normalise_reading("=A", "pʰaʔ³²*") == ["pʰaʔ³²_"]
    assert arch.normalise_reading("thi44 / thi mo") == ["thi⁴⁴", "thi mo"]
    assert arch.normalise_reading("  ") == []


@pytest.fixture
def toy_arch(toy):
    case, lock, cache = toy
    d = case.directory
    data = yaml.safe_load((d / "case.yaml").read_text(encoding="utf-8"))
    data["sources"]["book"] = {"adapter": "archetype", "path": "archetype/sample.csv"}
    data["archetype"] = {"edition": "book-1", "sample": "archetype/sample.csv", "show": ["a:Segments", "b:Form"],
                         "control": {"per_doculect": 1, "from": "a-b"}}
    data["collations"].append({"id": "book-a", "upstream": {"source": "book", "layer": "printed"},
                               "downstream": {"source": "a", "layer": "Form"},
                               "scribe": {"text": "scribes/book.yaml"}})
    (d / "scribes" / "book.yaml").write_text(
        'kind: text\nid: book\nversion: "1"\nrules:\n  - {id: underline, regex: "_", out: "*", type: NT}\n',
        encoding="utf-8")
    (d / "case.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    (d / "archetype").mkdir()
    (d / "archetype" / "sample.csv").write_text(",".join(arch.CSV_COLUMNS) + "\n", encoding="utf-8")
    return load_case(d), lock, cache


def test_sample_round_trip(toy_arch, tmp_path):
    case, lock, cache = toy_arch
    reader = SourceReader(case, lock, cache)
    rows = rows_from_precoded(case.id, "a-b", "x", precode(case, case.collation("a-b"), reader, SOUNDS))
    merge_first_pass(rows, {"toy:a-b:beijing:1585": {"type": "TY", "archetype_page": "to check"}})
    sample = arch.build_sample(case, rows, {})
    assert [(s.concept, s.priority) for s in sample if s.priority == "required"] == [("1585", "required")]
    assert sum(s.priority == "control" for s in sample) == 1  # only loci where all rows are automatic
    assert sample[0].shown["a:Segments"] == "ʂ u e i ⁵¹"

    xlsx = tmp_path / "sample.xlsx"
    counts = arch.export_sample(sample, xlsx, ["a:Segments", "b:Form"])
    assert counts == {"required": 1, "control": 1, "pages": 0}
    from openpyxl import load_workbook
    wb = load_workbook(xlsx)
    sh = wb[arch.SHEET]
    col = {c.value: c.column for c in sh[1]}
    for r in range(2, sh.max_row + 1):
        if sh.cell(row=r, column=col["concept"]).value == "1585":
            sh.cell(row=r, column=col["原书读法"]).value = "ʂuei51"
            sh.cell(row=r, column=col["页码"]).value = "12"
        else:
            sh.cell(row=r, column=col["原书读法"]).value = "=A"  # stored as a formula by the spreadsheet
    wb.save(xlsx)
    sample, filled = arch.import_sample(xlsx, sample, "S", "2026-11-10", "a:Segments")
    assert filled == 2
    csv_path = case.directory / "archetype" / "sample.csv"
    arch.write_sample_csv(sample, csv_path, "book-1")
    existing = arch.read_sample_csv(csv_path)
    assert existing[("beijing", "1585")]["readings"] == ["ʂuei⁵¹"]
    assert arch.fill_rows(rows, existing) == 2
    row = next(r for r in rows if r["concept"] == "1585")
    assert row["archetype_page"] == "p. 12" and row["archetype_reading"] == "ʂuei⁵¹"

    # a locus already checked keeps the reasons and row ids recorded when it was listed
    kept = arch.keep_entered(arch.build_sample(case, rows, {}), arch.read_sample_csv(csv_path))
    checked = next(s for s in kept if s.concept == "1585")
    assert checked.ids == existing[("beijing", "1585")]["apparatus_ids"].split()

    # the same in English: headings, priority labels and "sameA"
    en = tmp_path / "sample-en.xlsx"
    arch.export_sample(sample, en, ["a:Segments", "b:Form"], lang="en")
    wb = load_workbook(en)
    assert wb.sheetnames == ["Instructions", "Check"]
    sh = wb["Check"]
    col = {c.value: c.column for c in sh[1]}
    assert {"Priority", "Reading in the book", "Notes", "Page"} <= set(col)
    for r in range(2, sh.max_row + 1):
        if sh.cell(row=r, column=col["concept"]).value != "1585":
            sh.cell(row=r, column=col["Reading in the book"]).value = "sameA"
    wb.save(en)
    again, filled = arch.import_sample(en, sample, "S", "2026-11-29", "a:Segments")
    assert filled == 2 and next(s for s in again if s.concept == "1585").reading == "ʂuei⁵¹"
    # a new export keeps what was entered
    again = arch.keep_entered(arch.build_sample(case, rows, {}), existing)
    assert any(s.reading == "ʂuei⁵¹" for s in again)
    # a later round draws no new controls and keeps every locus listed before
    later = arch.build_sample(case, rows, {}, draw_controls=False)
    assert not any(s.priority == "control" for s in later)
    assert {(s.doculect, s.concept) for s in arch.keep_entered(later, existing)} == set(existing)

    comps, _, _ = compare(case, case.collation("book-a"), reader, SOUNDS)
    assert {c.locus.concept: c.explained for c in comps}["1585"] is True
    items = precode(case, case.collation("book-a"), reader, SOUNDS)
    assert len(items) == 2 and {p.precode for p in items} == {"identical"}  # unchecked loci are not 'upstream-missing'


def test_expected_pages_and_to_check():
    pages = {("beijing", "1585"): ("12", "睡"), ("beijing", "gloss:river"): ("56", "河")}
    assert arch.lookup_page(pages, "beijing", "3311", "*river") == ("56", "河")  # older concept id in the table
    assert arch.lookup_page(pages, "beijing", "1", "x") == ("", "")
    rows = [{"doculect": "beijing", "concept": c, "gloss": g, "archetype_page": p, "archetype_reading": ""}
            for c, g, p in (("1585", "sleep", ""), ("3311", "river", ""), ("7", "x", "to check"))]
    existing = {("beijing", "1585"): {"readings": [], "page": ""}}  # in the sample, not checked yet
    assert arch.fill_rows(rows, existing, pages) == 0
    assert [r["archetype_page"] for r in rows] == ["p. 12; to check", "p. 56", "to check"]
    existing[("beijing", "1585")] = {"readings": ["kʰuən⁵¹"], "page": "13"}
    assert arch.fill_rows(rows, existing, pages) == 1
    assert rows[0]["archetype_page"] == "p. 13" and rows[0]["archetype_reading"] == "kʰuən⁵¹"
