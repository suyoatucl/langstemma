"""Checks on the real liu2007 case. Skipped unless the witnesses are fetched."""

from pathlib import Path

import pytest

from langstemma.case import SourceReader, load_case
from langstemma.collate.project import compare, summarise
from langstemma.manifest import load_lock, verify

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache"
LOCK = load_lock(ROOT / "witnesses" / "manifest.lock.yaml")
READY = CACHE.exists() and not verify(LOCK, CACHE, ids=["liusinitic", "asjp"])

pytestmark = pytest.mark.skipif(not READY, reason="witnesses not fetched (run `langstemma fetch`)")


@pytest.fixture(scope="module")
def case():
    return load_case(ROOT / "cases" / "liu2007")


@pytest.fixture(scope="module")
def reader(case):
    return SourceReader(case, LOCK, CACHE)


def test_pilot_loci_are_reproduced(case, reader):
    from langstemma.align.loci import build_loci

    loci, _ = build_loci(case, case.collation("liusinitic-asjp"), reader)
    # 549 in the pilot of 3 November, plus 12 loci paired by the concept crosswalk
    assert len(loci) == 561


def test_lexibank_reexpansion_is_reproduced_exactly(case, reader):
    comps, _, _ = compare(case, case.collation("asjp-reexpansion"), reader, None)
    assert all(c.explained for c in comps) and len(comps) == 561


def test_asjp_lists_and_cldf_forms_agree(case, reader):
    comps, _, _ = compare(case, case.collation("asjp-lists-to-form"), reader, None)
    assert all(c.explained for c in comps) and len(comps) == 561


def test_forward_scribe_explains_most_loci(case, reader):
    from langstemma.sounds import CLTSProvider, find_clts

    provider = CLTSProvider(find_clts(CACHE, LOCK))
    preset_only = summarise(compare(case, case.collation("liusinitic-asjp"), reader, provider, ())[0])
    with_habits = summarise(compare(case, case.collation("liusinitic-asjp"), reader, provider)[0])
    assert 0.45 < preset_only.rate < with_habits.rate
    assert with_habits.rate > 0.85
    # explained: at least one reading reproduced; identical: the same set of readings
    assert (with_habits.explained, with_habits.identical) == (493, 476)


def test_liusinitic_layer_model(case, reader):
    comps, _, label = compare(case, case.collation("liusinitic-form-to-segments"), reader, None)
    assert label == "liusinitic-form-to-segments@0.1.1"
    assert len(comps) == 1818 and sum(c.explained for c in comps) == 1797
    assert summarise(comps).identical == 1795


def test_clts_presets():
    from langstemma.scribes.engine import Scribe, builtin_preset
    from langstemma.scribes.soundclass import SoundClassScribe
    from langstemma.sounds import CLTSProvider, find_clts

    provider = CLTSProvider(find_clts(CACHE, LOCK))
    bipa = Scribe.load(builtin_preset("bipa-normalise"))
    assert bipa.project(["tʂʰu˥˩"], provider).text == "ʈʂʰ u ⁵¹"
    strip = Scribe.load(builtin_preset("tone-strip"))
    assert strip.project("tʂʰ u ⁵¹".split(), provider).text == "ʈʂʰ u"
    sca = SoundClassScribe.load(builtin_preset("soundclass-sca"))
    assert sca.project(["tʂʰu⁵¹"], provider).text == "CY"  # SCA writes u as Y, as LingPy does
