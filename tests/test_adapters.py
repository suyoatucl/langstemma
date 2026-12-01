import json

import pytest

from langstemma.adapters import AdapterError
from langstemma.adapters import archetype, asjp, tabular
from langstemma.adapters.cldf import CLDFWordlist

T = "http://cldf.clld.org/v1.0/terms.rdf#"


@pytest.fixture
def cldf_dir(tmp_path):
    d = tmp_path / "cldf"
    d.mkdir()
    md = {"tables": [
        {"url": "forms.csv", "dc:conformsTo": T + "FormTable", "tableSchema": {"columns": [
            {"name": "ID", "propertyUrl": T + "id"},
            {"name": "Language_ID", "propertyUrl": T + "languageReference"},
            {"name": "Parameter_ID", "propertyUrl": T + "parameterReference"},
            {"name": "Value", "propertyUrl": T + "value"},
            {"name": "Form", "propertyUrl": T + "form"},
            {"name": "Segments", "propertyUrl": T + "segments", "separator": " "},
            {"name": "Source", "propertyUrl": T + "source", "separator": ";"}]}},
        {"url": "parameters.csv", "dc:conformsTo": T + "ParameterTable", "tableSchema": {"columns": [
            {"name": "ID", "propertyUrl": T + "id"}, {"name": "Name", "propertyUrl": T + "name"},
            {"name": "Concepticon_ID", "propertyUrl": T + "concepticonReference"}]}},
    ]}
    (d / "cldf-metadata.json").write_text(json.dumps(md), encoding="utf-8")
    (d / "forms.csv").write_text(
        "ID,Language_ID,Parameter_ID,Value,Form,Segments,Source\n"
        "1,BJ,water,ʂuei²¹³,ʂuei²¹³,ʂ u e i ²¹³,liu2007\n"
        "2,SZ,water,sʏ,sʏ,s ʏ,liu2007\n", encoding="utf-8")
    (d / "parameters.csv").write_text("ID,Name,Concepticon_ID\nwater,WATER,948\n", encoding="utf-8")
    return d


def test_cldf_reader(cldf_dir):
    wl = CLDFWordlist.open(cldf_dir)
    recs = list(wl.records("w", doculects={"BJ"}))
    assert len(recs) == 1
    r = recs[0]
    assert r.layers == {"Value": "ʂuei²¹³", "Form": "ʂuei²¹³", "Segments": "ʂ u e i ²¹³"}
    assert r.concepticon == "948" and r.gloss == "WATER" and r.extra["Source"] == "liu2007"


def test_cldf_reader_needs_a_form_table(tmp_path):
    (tmp_path / "cldf-metadata.json").write_text(json.dumps({"tables": []}), encoding="utf-8")
    with pytest.raises(AdapterError):
        CLDFWordlist.open(tmp_path)


LISTS = """header line
(I4,20X,10A1)
MANDARIN_BEIJING{ST.CHINESE|Sino-Tibetan,Chinese}
 1   39.90  116.40   989874880   kug   cmn
1 I\tuo //
9 all\tXXX //
11 one\ti, ii // a note
"""


def test_asjp_lists(tmp_path):
    p = tmp_path / "lists.txt"
    p.write_text(LISTS, encoding="utf-8")
    lists = asjp.read_lists(p)
    assert lists["MANDARIN_BEIJING"].items[11] == ("one", "i, ii", "a note")
    recs = list(asjp.records(p, "asjp"))
    assert [r.concept for r in recs] == ["1", "11"]  # XXX is skipped
    assert asjp.split_cell("i, ii") == ["i", "ii"]


def test_tabular_jsonl(tmp_path):
    p = tmp_path / "data.jsonl"
    p.write_text('{"concept_id": 1, "english": "I", "asjp": "mo*"}\n'
                 '{"concept_id": 2, "english": "you", "asjp": "mo, amo*"}\n', encoding="utf-8")
    recs = list(tabular.records(p, "hf", {"doculect": {"value": "wob"}, "concept": {"column": "concept_id"},
                                           "gloss": {"column": "english"}, "layers": {"data": "asjp"}}))
    assert [(r.doculect, r.concept, r.layers["data"]) for r in recs] == [("wob", "1", "mo*"), ("wob", "2", "mo, amo*")]
    with pytest.raises(AdapterError):
        list(tabular.records(p, "hf", {"concept": {"column": "nope"}, "layers": {"data": "asjp"}}))


def test_archetype_requires_columns(tmp_path):
    p = tmp_path / "sample.csv"
    p.write_text("edition,page,doculect,concept,reading\nliu2007-ed1,12,beijing,948,ʂuei²¹³\n", encoding="utf-8")
    recs = list(archetype.records(p))
    assert recs[0].layers["printed"] == "ʂuei²¹³" and recs[0].extra["page"] == "12"
    bad = tmp_path / "bad.csv"
    bad.write_text("edition,page\n", encoding="utf-8")
    with pytest.raises(AdapterError):
        list(archetype.records(bad))
