"""Text scribes, the BIPA and tone presets, sound classes and tokenising."""

import pytest

from langstemma.collate.project import load_preset
from langstemma.scribes.engine import Scribe, ScribeError, builtin_preset, preset_names
from langstemma.scribes.soundclass import SoundClassScribe
from langstemma.scribes.text import TextScribe
from langstemma.sounds import SoundInfo, TableProvider, tokenise

SOUNDS = TableProvider({
    "t": ("consonant", "voiceless alveolar stop consonant"),
    "tʰ": ("consonant", "aspirated voiceless alveolar stop consonant"),
    "ts": ("consonant", "voiceless alveolar sibilant affricate consonant"),
    "s": ("consonant", "voiceless alveolar sibilant fricative consonant"),
    "n": ("consonant", "voiced alveolar nasal consonant"),
    "a": ("vowel", "unrounded open front vowel"),
    "ã": ("vowel", "nasalized unrounded open front vowel"),
    "u": ("vowel", "rounded close back vowel"),
    "i": ("vowel", "unrounded close front vowel"),
    "ai": ("diphthong", "a i"),
    "⁵¹": ("tone", "falling tone"), "⁵": ("tone", "high tone"), "¹": ("tone", "low tone"),
}, classes={"dolgo": {"t": "T", "tʰ": "T", "ts": "S", "s": "S", "n": "N", "a": "V", "ã": "V", "u": "V",
                      "i": "V", "ai": "V"}})


def test_new_presets_are_listed_with_their_kind():
    names = preset_names()
    for n in ("bipa-normalise", "tone-strip", "tone-letters-to-digits", "tone-digits-to-letters",
              "tone-sandhi-citation", "tone-sandhi-surface", "soundclass-sca", "soundclass-dolgo",
              "soundclass-asjp", "soundclass-cv", "soundclass-art"):
        assert n in names
    assert load_preset("asjpcode-forward")["kind"] == "engine"
    assert load_preset("tone-sandhi-citation")["kind"] == "text"
    assert load_preset("soundclass-dolgo")["kind"] == "soundclass"


def test_tokenise_takes_the_longest_known_sound():
    assert tokenise("tʰai⁵¹", SOUNDS) == ["tʰ", "ai", "⁵¹"]
    assert tokenise("tsã", SOUNDS) == ["ts", "ã"]
    # an unknown character keeps the marks that follow it
    assert tokenise("xʰa", SOUNDS) == ["xʰ", "a"]


def test_bipa_normalise_and_tone_strip():
    bipa = Scribe.load(builtin_preset("bipa-normalise"))
    strip = Scribe.load(builtin_preset("tone-strip"))
    p = bipa.project(["tʰai⁵¹", "tsã⁵¹"], SOUNDS)
    assert p.text == "tʰ ai ⁵¹ + ts ã ⁵¹"
    assert {s.how for s in p.steps} == {"kept", "boundary"}
    q = strip.project("tʰ ai ⁵¹".split(), SOUNDS)
    assert q.text == "tʰ ai" and q.steps[-1].how == "dropped"


def test_grapheme_default_writes_the_normalised_grapheme():
    provider = lambda g: SoundInfo(g, "consonant", frozenset({"voiceless", "retroflex"}), (), "ʈʂ")  # noqa: E731
    s = Scribe.from_dict({"id": "x", "drop": [], "default": "grapheme"})
    assert s.project(["tʂ"], provider).text == "ʈʂ"
    with pytest.raises(ScribeError):
        Scribe.from_dict({"id": "x", "default": "letters"})


def test_text_scribe_rules_types_and_scope():
    ts = TextScribe.from_dict({
        "kind": "text", "id": "t", "version": "1", "normalise": "NFD",
        "classes": {"V": "aiu", "T": "⁰¹²³⁴⁵"},
        "rules": [
            {"id": "sandhi", "regex": "⁻{T}+", "out": "", "type": "TS"},
            {"id": "glide", "regex": "(?<!{V})i(?={V})", "out": "j", "type": "NT"},
            {"id": "local", "rule": "u > w / _ a", "type": "NT", "scope": ["here"]},
        ]})
    p = ts.project("tiã⁵¹⁻⁵⁵ ua⁵", "there")
    assert p.text == "tjã⁵¹ ua⁵"  # the nasal vowel matches through its base vowel in NFD
    assert p.fired == ["sandhi", "glide"] and p.types == ["TS", "NT"]
    assert ts.project("ua", "here").text == "wa"
    with pytest.raises(ScribeError):
        TextScribe.from_dict({"kind": "text", "id": "t", "rules": [{"id": "x"}]})


def test_tone_presets():
    cite = TextScribe.load(builtin_preset("tone-sandhi-citation"))
    surf = TextScribe.load(builtin_preset("tone-sandhi-surface"))
    assert cite.project("ɦ³⁴¹⁻³³ ɕy⁴⁴-²²").text == "ɦ³⁴¹ ɕy⁴⁴"
    assert surf.project("ɦ³⁴¹⁻³³ ɕy⁴⁴").text == "ɦ³³ ɕy⁴⁴"
    letters = TextScribe.load(builtin_preset("tone-digits-to-letters"))
    digits = TextScribe.load(builtin_preset("tone-letters-to-digits"))
    assert letters.project("ma⁵¹ ma⁰").text == "ma˥˩ ma⁰"
    assert digits.project("ma˥˩").text == "ma⁵¹"


def test_soundclass_scribe():
    sc = SoundClassScribe.from_dict({"kind": "soundclass", "id": "c", "system": "dolgo", "drop": ["tone"]})
    p = sc.project(["tʰai⁵¹", "+", "s", "a"], SOUNDS)
    assert p.text == "TV SV" and p.dropped == ["⁵¹"]
    assert sc.project(["x", "a"], SOUNDS).unknown == ["x"]
    with pytest.raises(ScribeError):
        SoundClassScribe.from_dict({"kind": "soundclass", "id": "c", "system": "nope"})
