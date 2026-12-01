"""Checks on the real wobe case. Skipped unless the witnesses are fetched."""

from pathlib import Path

import pytest

from langstemma.case import SourceReader, load_case
from langstemma.collate.project import compare
from langstemma.manifest import load_lock, verify

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache"
LOCK = load_lock(ROOT / "witnesses" / "manifest.lock.yaml")
READY = CACHE.exists() and not verify(LOCK, CACHE, ids=["asjp", "asjp-v19", "hf-wobe-asjp"])

pytestmark = pytest.mark.skipif(not READY, reason="witnesses not fetched (run `langstemma fetch`)")


@pytest.fixture(scope="module")
def case():
    return load_case(ROOT / "cases" / "wobe")


@pytest.fixture(scope="module")
def reader(case):
    return SourceReader(case, LOCK, CACHE)


def test_the_copy_reproduces_the_list(case, reader):
    comps, _, _ = compare(case, case.collation("asjp-hf"), reader, None)
    assert len(comps) == 30 and all(c.explained for c in comps)


def test_the_list_is_the_same_in_v19_and_v21(case, reader):
    comps, _, _ = compare(case, case.collation("asjp-v19-to-v21"), reader, None)
    assert len(comps) == 30 and all(c.explained for c in comps)


def test_synonyms_share_a_cell_in_the_copy(case, reader):
    cells = {r.concept: r.layers["data"] for r in reader.records("hf")}
    assert cells["2"] == "mo, amo*" and cells["92"] == "ma*o*, kw~iye"
