"""The witness manifest: what we study and where each copy comes from.

``witnesses/manifest.yaml`` is edited by hand. It declares works and
their editions, the witnesses (digital copies) of those works, and the
reference catalogues the pipeline relies on. Resolved facts (commit
hashes, file checksums, retrieval dates) live in the lock file; see
:mod:`langstemma.manifest.lock`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

SCHEMA = "langstemma-manifest/0.1"
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
SOURCE_KINDS = ("github", "huggingface-dataset", "git", "url")
ACCESS_VALUES = ("open", "public-domain", "restricted", "unknown")


class ManifestError(ValueError):
    """Raised when a manifest or lock file is invalid."""


@dataclass(frozen=True)
class Edition:
    id: str
    year: str
    publisher: str | None = None
    place: str | None = None
    access: str = "unknown"
    notes: str | None = None


@dataclass(frozen=True)
class Work:
    """A source that is copied: usually a printed book or an online database."""

    id: str
    title: str
    creators: tuple[str, ...]
    editions: tuple[Edition, ...]
    container: str | None = None
    notes: str | None = None


@dataclass(frozen=True)
class Source:
    """Where the files of a witness or reference come from.

    ``kind`` decides how ``ref`` is resolved:

    - ``github``: ``repo`` is ``owner/name``; ``ref`` is a tag, branch or commit.
    - ``huggingface-dataset``: ``repo`` is a dataset ID; ``ref`` is a revision.
    - ``git``: a repository cloned as a whole (used for reference catalogues).
    - ``url``: files are fetched from ``base`` plus their path; no revision.
    """

    kind: str
    repo: str | None = None
    ref: str | None = None
    base: str | None = None


@dataclass(frozen=True)
class Witness:
    id: str
    title: str
    format: str
    source: Source
    files: tuple[str, ...]
    works: tuple[str, ...] = ()
    licence: str | None = None
    attribution: str | None = None
    doi: str | None = None
    layers: tuple[str, ...] = ()
    notes: str | None = None


@dataclass(frozen=True)
class Reference:
    """A reference catalogue used by the pipeline, such as CLTS."""

    id: str
    title: str
    source: Source
    licence: str | None = None
    purpose: str | None = None


@dataclass(frozen=True)
class Manifest:
    works: tuple[Work, ...] = ()
    witnesses: tuple[Witness, ...] = ()
    references: tuple[Reference, ...] = ()
    path: Path | None = field(default=None, compare=False)

    def work(self, wid: str) -> Work:
        for w in self.works:
            if w.id == wid:
                return w
        raise KeyError(wid)

    def witness(self, wid: str) -> Witness:
        for w in self.witnesses:
            if w.id == wid:
                return w
        raise KeyError(wid)

    def reference(self, rid: str) -> Reference:
        for r in self.references:
            if r.id == rid:
                return r
        raise KeyError(rid)


def _require(d: dict[str, Any], key: str, where: str) -> Any:
    if key not in d or d[key] in (None, ""):
        raise ManifestError(f"{where}: missing '{key}'")
    return d[key]


def _str_or_none(value: Any) -> str | None:
    return None if value is None else str(value)


def _check_id(value: str, where: str, seen: set[str]) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise ManifestError(f"{where}: invalid id {value!r} (use lower case letters, digits, '.', '_' or '-')")
    if value in seen:
        raise ManifestError(f"{where}: duplicate id {value!r}")
    seen.add(value)
    return value


def _check_path(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise ManifestError(f"{where}: file paths must be non-empty strings")
    p = PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts or "\\" in value:
        raise ManifestError(f"{where}: file path {value!r} must be relative and must not contain '..'")
    return value


def parse_source(d: Any, where: str) -> Source:
    if not isinstance(d, dict):
        raise ManifestError(f"{where}: 'source' must be a mapping")
    kind = _require(d, "kind", where)
    if kind not in SOURCE_KINDS:
        raise ManifestError(f"{where}: unknown source kind {kind!r}; expected one of {', '.join(SOURCE_KINDS)}")
    src = Source(kind=kind, repo=_str_or_none(d.get("repo")), ref=_str_or_none(d.get("ref")),
                 base=_str_or_none(d.get("base")))
    if kind in ("github", "huggingface-dataset", "git"):
        if not src.repo or not src.ref:
            raise ManifestError(f"{where}: a {kind} source needs 'repo' and 'ref'")
        if kind in ("github", "git") and src.repo.count("/") != 1:
            raise ManifestError(f"{where}: 'repo' must look like 'owner/name'")
    if kind == "url" and not src.base:
        raise ManifestError(f"{where}: a url source needs 'base'")
    return src


def parse_manifest(data: Any, path: Path | None = None) -> Manifest:
    """Validate a manifest loaded from YAML and build the dataclasses."""
    if not isinstance(data, dict):
        raise ManifestError("manifest: top level must be a mapping")
    if data.get("schema") != SCHEMA:
        raise ManifestError(f"manifest: 'schema' must be {SCHEMA!r}")
    seen: set[str] = set()

    works = []
    for i, w in enumerate(data.get("works") or []):
        where = f"works[{i}]"
        wid = _check_id(_require(w, "id", where), where, seen)
        editions = []
        for j, e in enumerate(_require(w, "editions", where)):
            ew = f"{where}.editions[{j}]"
            access = str(e.get("access", "unknown"))
            if access not in ACCESS_VALUES:
                raise ManifestError(f"{ew}: 'access' must be one of {', '.join(ACCESS_VALUES)}")
            editions.append(Edition(
                id=_check_id(_require(e, "id", ew), ew, seen), year=str(_require(e, "year", ew)),
                publisher=_str_or_none(e.get("publisher")), place=_str_or_none(e.get("place")),
                access=access, notes=_str_or_none(e.get("notes"))))
        works.append(Work(id=wid, title=str(_require(w, "title", where)),
                          creators=tuple(str(c) for c in _require(w, "creators", where)),
                          editions=tuple(editions), container=_str_or_none(w.get("container")),
                          notes=_str_or_none(w.get("notes"))))
    work_ids = {w.id for w in works}

    witnesses = []
    for i, w in enumerate(data.get("witnesses") or []):
        where = f"witnesses[{i}]"
        wid = _check_id(_require(w, "id", where), where, seen)
        where = f"witness {wid!r}"
        files = _require(w, "files", where)
        if not isinstance(files, list):
            raise ManifestError(f"{where}: 'files' must be a list")
        paths = tuple(_check_path(f, where) for f in files)
        if len(set(paths)) != len(paths):
            raise ManifestError(f"{where}: duplicate file paths")
        refs = tuple(str(x) for x in (w.get("works") or []))
        unknown = [x for x in refs if x not in work_ids]
        if unknown:
            raise ManifestError(f"{where}: unknown work id(s) {', '.join(unknown)}")
        witnesses.append(Witness(
            id=wid, title=str(_require(w, "title", where)), format=str(_require(w, "format", where)),
            source=parse_source(_require(w, "source", where), where), files=paths, works=refs,
            licence=_str_or_none(w.get("licence")), attribution=_str_or_none(w.get("attribution")),
            doi=_str_or_none(w.get("doi")), layers=tuple(str(x) for x in (w.get("layers") or [])),
            notes=_str_or_none(w.get("notes"))))

    references = []
    for i, r in enumerate(data.get("references") or []):
        where = f"references[{i}]"
        rid = _check_id(_require(r, "id", where), where, seen)
        references.append(Reference(
            id=rid, title=str(_require(r, "title", where)), source=parse_source(_require(r, "source", where), where),
            licence=_str_or_none(r.get("licence")), purpose=_str_or_none(r.get("purpose"))))

    return Manifest(works=tuple(works), witnesses=tuple(witnesses), references=tuple(references), path=path)


def load_manifest(path: str | Path) -> Manifest:
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ManifestError(f"manifest not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ManifestError(f"{path}: invalid YAML: {exc}") from exc
    return parse_manifest(data, path=path)
