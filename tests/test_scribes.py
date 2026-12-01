from pathlib import Path

import pytest

from langstemma.scribes.engine import (
    Scribe, ScribeError, builtin_preset, compile_rewrite, loss_profile, preset_names,
)
from langstemma.sounds import TableProvider

SOUNDS = TableProvider({
    "s": ("consonant", "voiceless alveolar sibilant fricative consonant"),
    "ʂ": ("consonant", "voiceless retroflex sibilant fricative consonant"),
    "ɕ": ("consonant", "voiceless alveolo-palatal sibilant fricative consonant"),
    "tsʰ": ("consonant", "aspirated voiceless alveolar sibilant affricate consonant"),
    "tɕʰ": ("consonant", "aspirated voiceless alveolo-palatal sibilant affricate consonant"),
    "n": ("consonant", "voiced alveolar nasal consonant"),
    "ŋ": ("consonant", "voiced velar nasal consonant"),
    "j": ("consonant", "voiced palatal approximant consonant"),
    "i": ("vowel", "unrounded close front vowel"),
    "y": ("vowel", "rounded close front vowel"),
    "u": ("vowel", "rounded close back vowel"),
    "a": ("vowel", "unrounded open front vowel"),
    "ɑ": ("vowel", "unrounded open back vowel"),
    "ɑ̃": ("vowel", "nasalized unrounded open back vowel"),
    "e": ("vowel", "unrounded close-mid front vowel"),
    "ai": ("diphthong", "a i"),
    "²¹³": ("tone", "contour tone"),
})


@pytest.fixture
def forward():
    return Scribe.load(builtin_preset("asjpcode-forward"))


def test_presets_are_listed():
    assert "asjpcode-forward" in preset_names()


def test_core_mappings(forward):
    p = forward.project("ʂ u ɑ ²¹³".split(), SOUNDS)
    assert p.text == "Suo"
    assert [s.how for s in p.steps][-1] == "dropped"


def test_aspiration_nasalisation_and_diphthong(forward):
    assert forward.project(["tsʰ", "ai"], SOUNDS).text == "chai"
    assert forward.project(["ɑ̃"], SOUNDS).text == "o*"
    assert forward.project(["tɕʰ", "y"], SOUNDS).text == "Chi"


def test_boundaries_become_spaces(forward):
    assert forward.project("s a + n i".split(), SOUNDS).text == "sa ni"


def test_unknown_segments_are_reported(forward):
    p = forward.project(["s", "ʬ"], SOUNDS)
    assert p.text == "s?"
    assert p.unknown == ["ʬ"]


def test_scoped_conventions(forward):
    conv = {
        "overrides": [
            {"kind": "vowel", "all": ["open", "back", "unrounded"], "out": "a", "scope": ["beijing"]},
            {"grapheme": "ai", "out": "E", "scope": ["suzhou"]},
        ],
        "rewrites": [{"rule": "y > i / _ {V}"}],
    }
    s = forward.with_conventions(conv)
    assert s.project(["ɑ"], SOUNDS, "beijing").text == "a"
    assert s.project(["ɑ"], SOUNDS, "suzhou").text == "o"
    assert s.project(["ɑ̃"], SOUNDS, "beijing").text == "a*"  # modifiers still apply
    assert s.project(["ai"], SOUNDS, "suzhou").text == "E"  # grapheme conventions cover diphthongs
    p = s.project(["j", "a"], SOUNDS, "suzhou")
    assert p.text == "ia" and p.rewrites == ["y > i / _ {V}"]
    assert [x.how for x in s.project(["ɑ"], SOUNDS, "beijing").steps] == ["convention"]


def test_rewrite_contexts():
    classes = {"C": "ptk", "V": "aiu"}
    pat, dst = compile_rewrite("y > i / {C} _", classes)
    assert pat.sub(dst, "kya") == "kia" and pat.sub(dst, "ya") == "ya"
    pat, dst = compile_rewrite("h > 0 / _ #", classes)
    assert pat.sub(dst, "pah") == "pa" and dst == ""
    with pytest.raises(ScribeError):
        compile_rewrite("y > i / {Z} _", classes)
    with pytest.raises(ScribeError):
        compile_rewrite("nonsense", classes)


def test_loss_profile_lists_merges(forward):
    merges, dropped = loss_profile(forward, SOUNDS, {"s": 5, "ʂ": 3, "ɕ": 2, "i": 4, "y": 1, "²¹³": 7})
    by_out = {m.output: [g for g, _ in m.inputs] for m in merges}
    assert by_out["S"] == ["ʂ", "ɕ"]
    assert by_out["i"] == ["i", "y"]
    assert dropped == [("²¹³", 7)]


CLTS_DIRS = sorted(Path(__file__).resolve().parents[1].glob("cache/references/clts/*/pkg"))


@pytest.mark.skipif(not CLTS_DIRS, reason="CLTS not fetched (run `langstemma fetch clts`)")
def test_preset_with_clts(forward):
    from langstemma.sounds import CLTSProvider

    bipa = CLTSProvider(CLTS_DIRS[-1].parent)
    assert forward.project("tʂʰ ʅ ⁵⁵".split(), bipa).text == "Ch3"  # aspiration as h; apical vowel as 3
    assert forward.project("ɕ y e ⁵¹".split(), bipa).text == "Sie"
    assert forward.project("ŋ ɑ̃".split(), bipa).text == "No*"
    assert forward.project(["kʷ", "a"], bipa).text == "kw~a"
