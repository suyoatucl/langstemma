"""The census of reused sources: BibTeX parsing, groups, checks and pointers."""

from pathlib import Path

import pytest
import yaml

from langstemma.census import CensusError, load_census, parse_bibtex, run_census
from langstemma.census.core import totals
from langstemma.manifest import Lock, load_lock, parse_manifest, pin, verify

ROOT = Path(__file__).resolve().parents[1]

BIB = """@misc{1,
    author = {Key, Mary Ritchie},
    title = {Foo dictionary. In: Key, Mary Ritchie and Comrie, Bernard (eds.),
             The {Intercontinental} Dictionary Series. (Available online at http://ids.clld.org/contributions/7.)}
}

@misc{2,
    title = {Bar dictionary. In: Key, Mary Ritchie and Comrie, Bernard (eds.), The Intercontinental Dictionary Series.
             (Available online at http://ids.clld.org/contributions/8.); Smith, A. 1990. Bar grammar.}
}

@book{3,
    author = {Doe, J.},
    title = {Baz. In Kropp Dakubu (ed.), West African Language Data Sheets}
}
"""


def test_parse_bibtex_handles_nested_braces_and_lines():
    e = parse_bibtex(BIB)
    assert set(e) == {"1", "2", "3"}
    assert "The {Intercontinental} Dictionary Series" in e["1"]["title"]
    assert e["2"]["title"].endswith("Bar grammar.")


@pytest.fixture
def census_dir(tmp_path):
    up = tmp_path / "up"
    (up / "big" / "cldf").mkdir(parents=True)
    (up / "big" / "cldf" / "sources.bib").write_text(BIB, encoding="utf-8")
    (up / "big" / "cldf" / "forms.csv").write_text(
        "ID,Language_ID,Parameter_ID,Form,Source\n1,FOO,1,a,1\n2,BAR,1,b,2\n3,BAZ,1,c,3\n", encoding="utf-8")
    (up / "big" / "cldf" / "languages.csv").write_text(
        "ID,Glottocode,transcribers\nFOO,fooo1234,X\nBAR,barr1234,X\nBAZ,bazz1234,Y\n", encoding="utf-8")
    (up / "ids" / "cldf").mkdir(parents=True)
    (up / "ids" / "cldf" / "languages.csv").write_text(
        "ID,Name,Glottocode\n7,Foo,fooo1234\n8,Qux,quxx1234\n", encoding="utf-8")
    manifest = parse_manifest({
        "schema": "langstemma-manifest/0.1",
        "works": [{"id": "w", "title": "W", "creators": ["X"], "editions": [{"id": "w-1", "year": "2000"}]}],
        "witnesses": [
            {"id": "big", "title": "big", "format": "cldf", "works": ["w"], "source": {"kind": "url", "base": (up / "big").as_uri()},
             "files": ["cldf/sources.bib", "cldf/forms.csv", "cldf/languages.csv"]},
            {"id": "ids", "title": "ids", "format": "cldf", "works": ["w"], "source": {"kind": "url", "base": (up / "ids").as_uri()},
             "files": ["cldf/languages.csv"]}]})
    cache = tmp_path / "cache"
    lock = pin(manifest, Lock(), cache, today="2026-11-04")
    d = tmp_path / "census"
    d.mkdir()
    (d / "census.yaml").write_text(yaml.safe_dump({
        "schema": "langstemma-census/0.1", "id": "toy", "title": "Toy census",
        "source": {"witness": "big", "bibliography": "cldf/sources.bib", "forms": "cldf/forms.csv",
                   "languages": "cldf/languages.csv"},
        "groups": [
            {"id": "ids", "relation": "R1", "match": "Intercontinental Dictionary", "witness": "ids",
             "marker": "Intercontinental Dictionary Series", "pointer": {"regex": r"contributions/(\d+)"}},
            {"id": "walds", "relation": "R3", "match": "West African Language Data Sheets"}]}), encoding="utf-8")
    return d, lock, cache


def test_census_counts_checks_and_pointers(census_dir):
    d, lock, cache = census_dir
    (d / "checks.yaml").write_text(yaml.safe_dump({
        "combined": {"BAR": "IDS and Smith (1990)."},
        "pointer": {"BAR": "identity: the pointer names Qux."}}), encoding="utf-8")
    rows, per_group = run_census(load_census(d), lock, cache)
    by = {r["list"]: r for r in rows}
    assert by["FOO"]["pointer_agrees"] == "yes" and by["FOO"]["in_witness"] == "yes"
    assert by["BAR"]["decision"] == "combined" and by["BAR"]["pointer_agrees"] == "no"
    assert by["BAZ"]["group"] == "walds"
    s = {x["group"]: x for x in per_group}
    assert s["ids"]["lists"] == 2 and s["ids"]["combined"] == 1 and s["ids"]["pointer_identity"] == 1
    assert totals(per_group) == {"R1": 2, "R3": 1}


def test_census_requires_a_reason_for_each_disagreeing_pointer(census_dir):
    d, lock, cache = census_dir
    with pytest.raises(CensusError, match="BAR"):
        run_census(load_census(d), lock, cache)
    (d / "checks.yaml").write_text(yaml.safe_dump({"pointer": {"BAR": "because"}}), encoding="utf-8")
    with pytest.raises(CensusError, match="granularity"):
        load_census(d)


CACHE = ROOT / "cache"
LOCK = load_lock(ROOT / "witnesses" / "manifest.lock.yaml")
READY = CACHE.exists() and not verify(LOCK, CACHE, ids=["asjp", "northeuralex", "ids", "abvd", "wold",
                                                         "polyglottaafricana", "liusinitic", "beidasinitic", "lsi"])


@pytest.mark.skipif(not READY, reason="witnesses not fetched (run `langstemma fetch`)")
def test_asjp_census():
    rows, per_group = run_census(load_census(ROOT / "census" / "asjp-v21"), LOCK, CACHE)
    assert totals(per_group) == {"R1": 337, "R2": 205, "R2x": 29, "R3": 81}
    s = {x["group"]: x for x in per_group}
    assert sum(x["excluded"] for x in per_group) == 3 and sum(x["combined"] for x in per_group) == 12
    assert sum(x["statement_slips"] for x in per_group) == 8
    assert s["northeuralex"]["in_witness"] == 102 and s["koelle"]["in_witness"] == 183
