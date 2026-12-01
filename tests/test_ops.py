"""Pin, fetch and verify against a local file:// source (no network)."""

import hashlib

import pytest

from langstemma.manifest import (
    ManifestError, Lock, fetch, load_lock, parse_manifest, pin, verify, witness_dir, write_lock,
)


@pytest.fixture
def source_dir(tmp_path):
    d = tmp_path / "upstream"
    (d / "cldf").mkdir(parents=True)
    (d / "cldf" / "forms.csv").write_text("ID,Form\n1,Suei\n", encoding="utf-8")
    (d / "README.md").write_text("# upstream\n", encoding="utf-8")
    return d


@pytest.fixture
def manifest(source_dir):
    return parse_manifest({
        "schema": "langstemma-manifest/0.1",
        "works": [{"id": "w", "title": "T", "creators": ["C"], "editions": [{"id": "w-1", "year": "2000"}]}],
        "witnesses": [{"id": "a", "title": "A", "format": "cldf", "works": ["w"],
                       "source": {"kind": "url", "base": source_dir.as_uri()},
                       "files": ["cldf/forms.csv", "README.md"]}],
    })


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_pin_records_checksums_and_keeps_files(manifest, tmp_path):
    cache = tmp_path / "cache"
    lock = pin(manifest, Lock(), cache, today="2026-11-04")
    entry = lock.witnesses["a"]
    assert entry.retrieved == "2026-11-04"
    assert entry.revision is None
    files = {f.path: f for f in entry.files}
    assert files["cldf/forms.csv"].sha256 == sha("ID,Form\n1,Suei\n")
    assert files["README.md"].bytes == len("# upstream\n")
    assert (witness_dir(cache, entry) / "cldf" / "forms.csv").exists()


def test_lock_round_trip_and_verify(manifest, tmp_path):
    cache = tmp_path / "cache"
    lock = pin(manifest, Lock(), cache, today="2026-11-04")
    path = tmp_path / "manifest.lock.yaml"
    write_lock(lock, path)
    again = load_lock(path)
    assert again.witnesses["a"].files[0].sha256 == lock.witnesses["a"].files[0].sha256
    assert verify(again, cache) == []


def test_verify_detects_damage_and_fetch_repairs(manifest, tmp_path):
    cache = tmp_path / "cache"
    lock = pin(manifest, Lock(), cache, today="2026-11-04")
    target = witness_dir(cache, lock.witnesses["a"]) / "cldf" / "forms.csv"
    target.write_text("tampered", encoding="utf-8")
    (witness_dir(cache, lock.witnesses["a"]) / "README.md").unlink()
    issues = {(p.path, p.issue) for p in verify(lock, cache)}
    assert issues == {("cldf/forms.csv", "checksum"), ("README.md", "missing")}
    fetch(lock, cache)
    assert verify(lock, cache) == []


def test_fetch_refuses_changed_upstream(manifest, source_dir, tmp_path):
    lock = pin(manifest, Lock(), tmp_path / "cache1", today="2026-11-04")
    (source_dir / "cldf" / "forms.csv").write_text("ID,Form\n1,changed\n", encoding="utf-8")
    with pytest.raises(ManifestError, match="checksum mismatch"):
        fetch(lock, tmp_path / "cache2")


def test_unknown_ids_are_rejected(manifest, tmp_path):
    lock = pin(manifest, Lock(), tmp_path / "cache", today="2026-11-04")
    with pytest.raises(ManifestError, match="not in the lock"):
        verify(lock, tmp_path / "cache", ids=["nope"])
    with pytest.raises(ManifestError, match="unknown id"):
        pin(manifest, lock, tmp_path / "cache", ids=["nope"])
