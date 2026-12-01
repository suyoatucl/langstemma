"""A small case end to end: manifest, lock, case file, loci and projection."""

import pytest

from conftest import SOUNDS
from langstemma.align.loci import build_all_loci, build_loci
from langstemma.case import CaseError, SourceReader, check_sources
from langstemma.collate.project import compare, load_conventions, summarise
from langstemma.manifest import Lock


def test_loci_and_projection(toy):
    case, lock, cache = toy
    assert check_sources(case) == []
    reader = SourceReader(case, lock, cache)
    loci, _ = build_loci(case, case.collation("a-b"), reader)
    assert [l.concept for l in loci] == ["671", "948", "1040", "1202", "1585"]
    comps, _, label = compare(case, case.collation("a-b"), reader, SOUNDS)
    assert label == "asjpcode-forward@0.1.1"
    by = {c.locus.concept: c for c in comps}
    assert by["948"].explained and by["1202"].explained and by["1040"].explained
    assert not by["1585"].explained and (by["1585"].best_expected, by["1585"].best_actual) == ("Suei", "Sue")
    s = summarise(comps)
    assert s.explained == 3 and s.identical <= s.explained
    identity, _, _ = compare(case, case.collation("b-internal"), reader, None)
    assert all(c.explained for c in identity)


def test_concept_crosswalk_pairs_loci(toy):
    case, lock, cache = toy
    s = build_all_loci(case, case.collation("a-b"), SourceReader(case, lock, cache))
    assert not s.only_upstream and not s.only_downstream
    hair = [l for l in s.paired if l.concept == "1040"][0]
    assert hair.upstream[0].record.extra["concepticon_in_source"] == "2648"


def test_conventions_follow_review_status(toy):
    case, lock, cache = toy
    path = case.directory / "scribes" / "habits.yaml"
    assert len(load_conventions(path)["overrides"]) == 1  # the rejected entry is dropped
    assert load_conventions(path, statuses=["rejected"])["overrides"][0]["grapheme"] == "e"
    reader = SourceReader(case, lock, cache)
    base = {c.locus.concept: c for c in compare(case, case.collation("a-b"), reader, SOUNDS, ())[0]}
    assert not base["1202"].explained  # without the convention, [ɑ] is written o


def test_missing_witness_is_explained(toy):
    case, _, cache = toy
    with pytest.raises(CaseError, match="not in the lock"):
        SourceReader(case, Lock(), cache).file(case.sources["a"])
