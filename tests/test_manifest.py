from pathlib import Path

import pytest
import yaml

from langstemma.manifest import ManifestError, load_manifest, parse_manifest

ROOT = Path(__file__).resolve().parents[1]


def minimal(**overrides):
    data = {
        "schema": "langstemma-manifest/0.1",
        "works": [{"id": "w1", "title": "A book", "creators": ["X"],
                   "editions": [{"id": "w1-ed1", "year": 1900, "access": "public-domain"}]}],
        "witnesses": [{"id": "a", "title": "Copy A", "format": "csv", "works": ["w1"],
                       "source": {"kind": "url", "base": "file:///tmp"}, "files": ["data.csv"]}],
    }
    data.update(overrides)
    return data


def test_project_manifest_is_valid():
    m = load_manifest(ROOT / "witnesses" / "manifest.yaml")
    ids = {w.id for w in m.witnesses}
    assert {"liusinitic", "asjp", "polyglottaafricana", "hf-wobe-asjp"} <= ids
    assert m.reference("clts").source.ref == "v2.3.0"
    for w in m.witnesses:
        assert w.licence, f"{w.id} has no licence"
        assert w.works, f"{w.id} is not linked to a work"


def test_minimal_manifest_parses():
    m = parse_manifest(minimal())
    assert m.witness("a").source.base == "file:///tmp"
    assert m.works[0].editions[0].year == "1900"


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d.update(schema="other"), "schema"),
    (lambda d: d["witnesses"].append(dict(d["witnesses"][0])), "duplicate id"),
    (lambda d: d["witnesses"][0].update(works=["nope"]), "unknown work"),
    (lambda d: d["witnesses"][0].update(files=["../x.csv"]), "must be relative"),
    (lambda d: d["witnesses"][0].update(files=["/etc/passwd"]), "must be relative"),
    (lambda d: d["witnesses"][0].update(id="Bad Id"), "invalid id"),
    (lambda d: d["witnesses"][0].update(source={"kind": "ftp"}), "unknown source kind"),
    (lambda d: d["witnesses"][0].update(source={"kind": "github", "repo": "x"}), "needs 'repo' and 'ref'"),
    (lambda d: d["witnesses"][0].update(source={"kind": "github", "repo": "x", "ref": "v1"}), "owner/name"),
    (lambda d: d["works"][0]["editions"][0].update(access="maybe"), "access"),
])
def test_invalid_manifests_are_rejected(mutate, message):
    data = minimal()
    mutate(data)
    with pytest.raises(ManifestError, match=message):
        parse_manifest(data)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(ManifestError, match="not found"):
        load_manifest(tmp_path / "absent.yaml")


def test_yaml_round_trip(tmp_path):
    p = tmp_path / "m.yaml"
    p.write_text(yaml.safe_dump(minimal()), encoding="utf-8")
    assert load_manifest(p).witness("a").files == ("data.csv",)
