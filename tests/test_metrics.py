"""Loss and visibility measures on the toy case."""

from pathlib import Path

import pytest

from conftest import SOUNDS
from langstemma.case import SourceReader
from langstemma.metrics import author_matches, lost_contrasts, recoverability, visibility


def test_lost_contrasts_and_recoverability(toy):
    case, lock, cache = toy
    reader = SourceReader(case, lock, cache)
    rows, summary = lost_contrasts(case, case.collation("a-b"), reader, SOUNDS)
    got = {frozenset((r["gloss_1"], r["gloss_2"])): r["class"] for r in rows}
    assert got == {frozenset(("WATER", "SAND")): "other", frozenset(("BIG", "HAIR")): "merger"}
    s = summary[0]
    assert s["lost"] == 2 and s["pairs_distinct_upstream"] == 10 and s["distinct_merger"] == 1
    rec = recoverability(case, case.collation("a-b"), reader, SOUNDS)[0]
    # the forms written alike come from different upstream forms
    assert rec["downstream_forms"] == 2 and rec["from_one_upstream_form"] == 1
    assert rec["h_tone_bits"] == pytest.approx(1.5)  # all tones dropped: ²¹³ once, ⁵¹ twice, ⁵⁵ once


def test_attribution_and_visibility(tmp_path: Path):
    creators = ["Liu Lili 刘俐李", "Wang Hongzhong 王洪钟", "Bai Ying 柏莹"]
    assert author_matches(creators[0], "刘俐李")
    assert author_matches(creators[1], "Líu, L.; Wáng, H.; Bǎi, Y.")
    assert not author_matches(creators[1], "刘俐李")
    # surnames only, in an author-date citation; another person with the same surname is not a match
    assert author_matches("Hofer, Verena", "Hofer and Link (1980), West African language data sheets")
    assert author_matches("Link, Christa", "Hofer and Link (1980)")
    assert not author_matches("Hofer, Verena", "Hofer, K. (2001)")
    p = tmp_path / "v.yaml"
    p.write_text("witnesses:\n  w:\n    cited_authors: 'Líu, L.'\n    licence: {value: 'no', note: n}\n",
                 encoding="utf-8")
    vis, att = visibility(p, creators)
    assert vis[0]["licence"] == "no" and att[0]["fidelity"] == "1/3"
