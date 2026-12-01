"""The stemma: edge measures, agreement, variant origins and the DOT drawing."""

import yaml

from conftest import SOUNDS
from langstemma.apparatus.build import rows_from_precoded
from langstemma.case import SourceReader, load_case
from langstemma.collate.precode import precode
from langstemma.stemma import build_stemma, to_dot
from langstemma.stemma.core import render


def test_stemma_on_toy(toy, tmp_path):
    case, lock, cache = toy
    d = case.directory
    (d / "stemma").mkdir()
    (d / "stemma" / "stemma.yaml").write_text(yaml.safe_dump({
        "title": "Toy",
        "nodes": [{"id": "a:Segments", "kind": "layer", "group": "a", "label": "A Segments"},
                  {"id": "b:Form", "kind": "layer", "group": "b", "label": "B Form"}],
        "groups": [{"id": "a", "label": "A", "colour": 1}, {"id": "b", "label": "B | second line", "colour": 2}],
        "edges": [{"from": "a:Segments", "to": "b:Form", "collation": "a-b", "evidence": "both",
                   "transformation": "transcription"}],
    }), encoding="utf-8")
    data = yaml.safe_load((d / "case.yaml").read_text(encoding="utf-8"))
    data["stemma"] = {"spec": "stemma/stemma.yaml", "origins": {"variants": "a-b", "earlier": "b-internal"}}
    (d / "case.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    case = load_case(d)
    reader = SourceReader(case, lock, cache)
    rows = rows_from_precoded(case.id, "a-b", "x", precode(case, case.collation("a-b"), reader, SOUNDS))
    spec, tables = build_stemma(case, reader, SOUNDS, rows)
    m = spec["edges"][0]["measures"]
    assert (m["loci"], m["explained"]) == (5, 3) and m["irreversible"] == {"TD": 1}
    assert {r["origin"] for r in tables["variant-origins.csv"]} == {"already in the earlier version"}
    agree = tables["agreement.csv"][0]
    assert (agree["informative_loci"], agree["same_class"]) == (2, 0)
    dot = to_dot(spec)
    assert '"a:Segments" -> "b:Form" [style=solid' in dot and "penwidth=2.6" in dot and "second line" in dot
    p = tmp_path / "s.dot"
    p.write_text(dot, encoding="utf-8")
    written = render(p, ("svg",))
    assert written == [] or written[0].read_text(encoding="utf-8").startswith("<?xml")


def test_stand_in_departures_are_left_out(toy):
    case, lock, cache = toy
    d = case.directory
    (d / "stemma").mkdir()
    (d / "stemma" / "stemma.yaml").write_text(yaml.safe_dump({
        "title": "Toy",
        "nodes": [{"id": "a:Segments", "kind": "layer", "label": "A"}, {"id": "b:Form", "kind": "layer", "label": "B"}],
        "edges": [{"from": "a:Segments", "to": "b:Form", "collation": "a-b", "measured_through": "a:Segments"}],
    }), encoding="utf-8")
    data = yaml.safe_load((d / "case.yaml").read_text(encoding="utf-8"))
    data["stemma"] = {"spec": "stemma/stemma.yaml", "origins": {"variants": "a-b", "earlier": "b-internal"}}
    (d / "case.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    case = load_case(d)
    reader = SourceReader(case, lock, cache)
    rows = rows_from_precoded(case.id, "a-b", "x", precode(case, case.collation("a-b"), reader, SOUNDS))
    coded = [r for r in rows if r["status"] != "auto"]
    assert len(coded) == 2
    coded[0]["departs"], coded[1]["departs"] = "upstream", "downstream"
    spec, tables = build_stemma(case, reader, SOUNDS, rows)
    m = spec["edges"][0]["measures"]
    assert sum(m["variants"].values()) == 1 and sum(m["stand_in_departures"].values()) == 1
    assert m["departs"] == {"downstream": 1}
    assert [r["id"] for r in tables["variant-origins.csv"]] == [coded[1]["id"]]
    # a loss in the stand-in layer (type UL) is the stand-in's too, checked or not
    coded[1].update(departs="", type="UL")
    m = build_stemma(case, reader, SOUNDS, rows)[0]["edges"][0]["measures"]
    assert m["variants"] == {} and sum(m["stand_in_departures"].values()) == 2


def test_comparison_edges_and_count_only_collations(toy):
    case, lock, cache = toy
    d = case.directory
    (d / "stemma").mkdir()
    (d / "stemma" / "stemma.yaml").write_text(yaml.safe_dump({
        "title": "Toy",
        "nodes": [{"id": "a:Segments", "kind": "layer", "label": "A"}, {"id": "b:Form", "kind": "layer", "label": "B"}],
        "edges": [{"from": "a:Segments", "to": "b:Form", "collation": "a-b", "kind": "comparison",
                   "measured_through": "a:Segments", "transformation": "compared"}],
    }), encoding="utf-8")
    data = yaml.safe_load((d / "case.yaml").read_text(encoding="utf-8"))
    data["stemma"] = {"spec": "stemma/stemma.yaml"}
    for c in data["collations"]:
        if c["id"] == "a-b":
            c["apparatus"] = False
    (d / "case.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    case = load_case(d)
    reader = SourceReader(case, lock, cache)
    spec, _ = build_stemma(case, reader, SOUNDS, [])
    m = spec["edges"][0]["measures"]
    # kept out of the apparatus: the designed changes come from pre-coding on the spot
    assert (m["loci"], m["explained"]) == (5, 3) and m["irreversible"] == {"TD": 1}
    dot = to_dot(spec)
    assert "arrowhead=none" in dot and "constraint=false" in dot and "compared, not copied" in dot
    spec["edges"][0]["kind"] = "other"
    from langstemma.stemma.core import StemmaError, load_spec
    bad = d / "stemma" / "bad.yaml"
    bad.write_text(yaml.safe_dump({k: spec[k] for k in ("title", "nodes")} | {"edges": [
        {"from": "a:Segments", "to": "b:Form", "kind": "other"}]}), encoding="utf-8")
    try:
        load_spec(bad)
    except StemmaError as err:
        assert "descent or comparison" in str(err)
    else:
        raise AssertionError("an unknown edge kind was accepted")


def test_reviewed_automatic_rows_are_not_variants():
    from langstemma.apparatus.schema import is_variant

    habit = {"precode": "habit", "status": "reviewed", "type": "CV"}
    assert not is_variant(habit)  # accepted in the sample
    assert is_variant({**habit, "status": "changed", "type": "TY"})  # recoded as a typing error
    assert not is_variant({**habit, "status": "changed", "type": "CV"})  # only a facet changed
    assert is_variant({"precode": "residual", "status": "reviewed", "type": "MO"})
