"""Report tables: variant types by edge (V3), the apparatus excerpt (V5) and the visibility audit (V8)."""

from pathlib import Path

import pytest

from langstemma.case import Case, Collation, LayerRef, load_case
from langstemma.report import apparatus_excerpt, variant_types, write_combined, write_report
from langstemma.report.tables import CAUSES

ROOT = Path(__file__).resolve().parents[1]


def _row(cid, doc, con, type_, precode="residual", status="first-pass", departs="", cause="", up="u", down="d"):
    return {"id": f"t:{cid}:{doc}:{con}", "collation": cid, "doculect": doc, "concept": con, "type": type_,
            "precode": precode, "status": status, "departs": departs, "cause": cause, "flags": "",
            "upstream": up, "downstream": down}


def _case(tmp_path, report=None):
    cols = [Collation("book-a", LayerRef("book", "printed"), LayerRef("a", "Form"), {}),
            Collation("a-b", LayerRef("a", "Segments"), LayerRef("b", "Form"), {})]
    return Case(id="t", title="Toy", directory=tmp_path, sources={}, doculects=[{"id": "x", "name": "X"}],
                collations=cols, report=report or {})


def test_variant_types_count_every_row_once(tmp_path):
    case = _case(tmp_path)
    spec = {"nodes": [{"id": "book", "label": "Book"}, {"id": "a:Form", "group": "a", "label": "Form"},
                      {"id": "b:Form", "group": "b", "label": "Form"}],
            "groups": [{"id": "a", "siglum": "A"}, {"id": "b"}],
            "edges": [{"from": "book", "to": "a:Form", "collation": "book-a"},
                      {"from": "book", "to": "b:Form", "collation": "a-b", "measured_through": "a:Form"},
                      {"from": "b:Form", "to": "b:Form", "collation": "absent", "measures": {"loci": 7}}]}
    rows = [_row("book-a", "x", "1", "NONE", "identical", "auto"), _row("book-a", "x", "2", "TY", departs="downstream"),
            _row("book-a", "x", "3", "TY", cause="unknown"),
            _row("a-b", "x", "1", "TD", "designed", "auto"), _row("a-b", "x", "2", "TY", departs="upstream"),
            _row("a-b", "x", "3", "UL"), _row("a-b", "x", "4", "MO", departs="downstream"),
            _row("a-b", "x", "5", "CV", "habit", "auto")]
    v3 = variant_types(case, spec, rows)
    first, second, third = v3
    assert first["edge"] == "Book → A Form"
    assert (first["no_difference"], first["error"], first["unknown"], first["variants"]) == (1, 1, 1, 2)
    assert second["edge"] == "Book → b Form (measured through A Form)"
    assert (second["stand_in"], second["stand_in_types"]) == (2, "TY 1, UL 1")
    assert (second["design"], second["habit"], second["choice"], second["variants"]) == (1, 1, 1, 1)
    for r in (first, second):
        assert r["no_difference"] + sum(r[c] for c in CAUSES) + r["stand_in"] == r["loci"]
    assert third["in_apparatus"] == "no" and third["loci"] == 7


def test_apparatus_excerpt_writes_entries(tmp_path):
    report = {"excerpt": {"collations": ["book-a", "a-b"], "layers": ["book:printed", "a:Form", "b:Form"],
                          "sigla": {"book:printed": "Book", "a:Form": "A", "a:Segments": "A seg", "b:Form": "B"},
                          "loci": [{"doculect": "x", "concept": "2", "comment": "c"}]}}
    case = _case(tmp_path, report)
    rows = [_row("book-a", "x", "2", "TY", departs="downstream", up="vu", down="v"),
            _row("a-b", "x", "2", "NONE", "identical", "auto")]
    alignment = [{"id": "t:x:2", "gloss": "*rain", "book:printed": "vu", "a:Form": "v", "b:Form": "vu"}]
    sample = [{"doculect": "x", "concept": "2", "page": "119", "characters": "雨"}]
    entries, readings, cols = apparatus_excerpt(case, rows, alignment, sample)
    assert entries[0]["locus"] == "RAIN 雨 (X)" and entries[0]["page"] == "119"
    assert entries[0]["entry"] == "vu Book] v A (TY; departs: A)"
    assert cols == ["locus", "page", "Book", "A", "B"] and readings[0]["B"] == "vu"


def test_report_on_the_liu2007_case(tmp_path):
    case = load_case(ROOT / "cases" / "liu2007")
    paths, tables = write_report(case, tmp_path)
    assert {p.name for p in paths} >= {"variant-types.md", "apparatus-excerpt.md", "visibility.md"}
    main = next(r for r in tables["variant-types"] if r["collation"] == "liusinitic-asjp")
    assert (main["loci"], main["variants"], main["stand_in"]) == (561, 39, 31)
    assert main["edge"].startswith("A Segments (standing in for the printed source) compared with B")
    v19 = next(r for r in tables["variant-types"] if r["collation"] == "liusinitic-asjp-v19")
    assert (v19["in_apparatus"], v19["loci"]) == ("no", 360)
    assert main["no_difference"] + sum(main[c] for c in CAUSES) + main["stand_in"] == 561
    assert len(tables["apparatus-excerpt"]) == 6 and len(tables["visibility"]) == 2
    combined = write_combined([tables, tables], tmp_path / "all")
    assert (tmp_path / "all" / "visibility.md").exists() and (tmp_path / "all" / "variant-types.md") in combined
    # the figure leaves out the edge from the book, whose loci were chosen for checking
    assert [e.get("collation") for e in tables["figure"][1:]] == [
        "liusinitic-form-to-segments", "liusinitic-asjp", "asjp-lists-to-form", "asjp-reexpansion"]


def test_figure_is_drawn(tmp_path):
    pytest.importorskip("matplotlib")
    from langstemma.report.figure import draw_variant_types

    rows = [{"heading": "Case"},
            {"label": "A → B", "loci": 10, "no_difference": 4, "design": 3, "habit": 1, "error": 1, "choice": 0,
             "unknown": 0, "stand_in": 1}]
    paths = draw_variant_types(rows, tmp_path / "v3", formats=("svg", "png"))
    assert all(p.exists() and p.stat().st_size > 1000 for p in paths)
    assert "Fault of the stand-in" in (tmp_path / "v3.svg").read_text(encoding="utf-8")
