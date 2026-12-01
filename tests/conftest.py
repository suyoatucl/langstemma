"""Shared fixtures: a toy case with two CLDF witnesses served from file:// URLs."""

import json
from pathlib import Path

import pytest
import yaml

from langstemma.case import load_case
from langstemma.manifest import Lock, parse_manifest, pin
from langstemma.sounds import TableProvider

T = "http://cldf.clld.org/v1.0/terms.rdf#"

SOUNDS = TableProvider({
    "ʂ": ("consonant", "voiceless retroflex sibilant fricative consonant"),
    "s": ("consonant", "voiceless alveolar sibilant fricative consonant"),
    "t": ("consonant", "voiceless alveolar stop consonant"),
    "u": ("vowel", "rounded close back vowel"),
    "e": ("vowel", "unrounded close-mid front vowel"),
    "i": ("vowel", "unrounded close front vowel"),
    "a": ("vowel", "unrounded open front vowel"),
    "ɑ": ("vowel", "unrounded open back vowel"),
    "²¹³": ("tone", "contour tone"), "⁵¹": ("tone", "falling tone"), "⁵⁵": ("tone", "level tone"),
})

PARAMETERS = "ID,Name,Concepticon_ID\nwater,WATER,948\nsleep,SLEEP,1585\nsand,SAND,671\nbig,BIG,1202\nhair,HAIR,2648\n"


def write_cldf(d: Path, rows: list[tuple[str, str, str, str, str]], parameters: str = PARAMETERS) -> None:
    d.mkdir(parents=True)
    cols = (("ID", "id"), ("Language_ID", "languageReference"), ("Parameter_ID", "parameterReference"),
            ("Form", "form"), ("Segments", "segments"))
    md = {"tables": [
        {"url": "forms.csv", "dc:conformsTo": T + "FormTable",
         "tableSchema": {"columns": [{"name": n, "propertyUrl": T + p} for n, p in cols]}},
        {"url": "parameters.csv", "dc:conformsTo": T + "ParameterTable", "tableSchema": {"columns": [
            {"name": "ID", "propertyUrl": T + "id"}, {"name": "Name", "propertyUrl": T + "name"},
            {"name": "Concepticon_ID", "propertyUrl": T + "concepticonReference"}]}}]}
    (d / "cldf-metadata.json").write_text(json.dumps(md), encoding="utf-8")
    lines = ["ID,Language_ID,Parameter_ID,Form,Segments"] + [",".join(r) for r in rows]
    (d / "forms.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (d / "parameters.csv").write_text(parameters, encoding="utf-8")


@pytest.fixture
def toy(tmp_path):
    """A case with loci that are designed, habitual, residual and misplaced."""
    up = tmp_path / "upstream"
    write_cldf(up / "a" / "cldf", [
        ("1", "BJ", "water", "ʂuei²¹³", "ʂ u e i ²¹³"),
        ("2", "BJ", "sleep", "ʂuei⁵¹", "ʂ u e i ⁵¹"),
        ("3", "BJ", "sand", "sa⁵⁵", "s a ⁵⁵"),
        ("4", "BJ", "big", "tɑ⁵¹", "t ɑ ⁵¹"),
        ("5", "BJ", "hair", "tʰa", "t a"),
    ])
    write_cldf(up / "b" / "cldf", [
        ("1", "M_BJ", "water", "Suei", "ʃ u e i"),
        ("2", "M_BJ", "sleep", "Sue", "ʃ u e"),
        ("3", "M_BJ", "sand", "Suei", "ʃ u e i"),
        ("4", "M_BJ", "big", "ta", "t ɐ"),
        ("5", "M_BJ", "hair", "ta", "t ɐ"),
    ], parameters=PARAMETERS.replace("hair,HAIR,2648", "hair,HAIR,1040"))
    manifest = parse_manifest({
        "schema": "langstemma-manifest/0.1",
        "works": [{"id": "book", "title": "B", "creators": ["X"], "editions": [{"id": "book-1", "year": "2007"}]}],
        "witnesses": [
            {"id": w, "title": w, "format": "cldf", "works": ["book"],
             "source": {"kind": "url", "base": (up / w).as_uri()},
             "files": ["cldf/cldf-metadata.json", "cldf/forms.csv", "cldf/parameters.csv"]} for w in ("a", "b")],
    })
    cache = tmp_path / "cache"
    lock = pin(manifest, Lock(), cache, today="2026-11-04")
    case_dir = tmp_path / "case"
    (case_dir / "scribes").mkdir(parents=True)
    (case_dir / "case.yaml").write_text(yaml.safe_dump({
        "schema": "langstemma-case/0.1", "id": "toy", "title": "Toy",
        "sources": {"a": {"adapter": "cldf", "path": "cldf/cldf-metadata.json"},
                    "b": {"adapter": "cldf", "path": "cldf/cldf-metadata.json"}},
        "doculects": [{"id": "beijing", "a": "BJ", "b": "M_BJ"}],
        "concept_crosswalk": [{"source": "a", "from": "2648", "to": "1040"}],
        "collations": [
            {"id": "a-b", "upstream": {"source": "a", "layer": "Segments"},
             "downstream": {"source": "b", "layer": "Form"},
             "scribe": {"preset": "asjpcode-forward", "conventions": ["scribes/habits.yaml"]}},
            {"id": "b-internal", "upstream": {"source": "b", "layer": "Form"},
             "downstream": {"source": "b", "layer": "Form"}, "scribe": {"identity": True}, "apparatus": False}],
    }), encoding="utf-8")
    (case_dir / "scribes" / "habits.yaml").write_text(
        "# toy conventions\n\n" + yaml.safe_dump({"overrides": [
            {"kind": "vowel", "all": ["open", "back", "unrounded"], "out": "a", "scope": ["beijing"],
             "status": "candidate"},
            {"grapheme": "e", "out": "", "scope": ["beijing"], "status": "rejected"}]}, allow_unicode=True),
        encoding="utf-8")
    return load_case(case_dir), lock, cache
