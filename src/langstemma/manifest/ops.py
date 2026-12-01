"""Pin, fetch and verify witnesses.

Cache layout (the cache is never committed)::

    cache/witnesses/<id>/<revision>/<path>     files of a witness
    cache/references/<id>/<revision>/          a reference catalogue clone
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .lock import Lock, LockedEntry, LockedFile
from .remote import clone_at, download, file_url, resolve_revision, sha256_file
from .schema import Manifest, ManifestError

Report = Callable[[str], None]


def _quiet(_: str) -> None:
    pass


def _today() -> str:
    return dt.date.today().isoformat()


def witness_dir(cache_dir: str | Path, entry: LockedEntry) -> Path:
    """Directory that holds the cached files of a locked witness."""
    return Path(cache_dir) / "witnesses" / entry.id / (entry.revision or "unversioned")


def reference_dir(cache_dir: str | Path, entry: LockedEntry) -> Path:
    return Path(cache_dir) / "references" / entry.id / (entry.revision or "unversioned")


def _select(all_ids: Iterable[str], wanted: Iterable[str] | None) -> list[str]:
    all_ids = list(all_ids)
    if not wanted:
        return all_ids
    wanted = list(wanted)
    unknown = [w for w in wanted if w not in all_ids]
    if unknown:
        raise ManifestError(f"unknown id(s): {', '.join(unknown)}")
    return [i for i in all_ids if i in wanted]


def pin(manifest: Manifest, lock: Lock, cache_dir: str | Path, ids: Iterable[str] | None = None,
        today: str | None = None, report: Report = _quiet) -> Lock:
    """Resolve revisions, download every declared file and record checksums.

    Entries not selected by ``ids`` are kept as they are in ``lock``.
    """
    today = today or _today()
    all_ids = [w.id for w in manifest.witnesses] + [r.id for r in manifest.references]
    for eid in _select(all_ids, ids):
        if any(w.id == eid for w in manifest.witnesses):
            w = manifest.witness(eid)
            revision = resolve_revision(w.source)
            report(f"{eid}: {w.source.repo or w.source.base} @ {w.source.ref or '-'} -> {revision or 'no revision'}")
            entry = LockedEntry(id=eid, kind=w.source.kind, repo=w.source.repo, ref=w.source.ref,
                                revision=revision, retrieved=today)
            target = witness_dir(cache_dir, entry)
            for path in w.files:
                url = file_url(w.source, revision, path)
                digest, size = download(url, target / path)
                entry.files.append(LockedFile(path=path, url=url, sha256=digest, bytes=size))
                report(f"  {path}  {size:,} bytes  sha256 {digest[:12]}")
            lock.witnesses[eid] = entry
        else:
            r = manifest.reference(eid)
            revision = resolve_revision(r.source)
            report(f"{eid}: {r.source.repo} @ {r.source.ref} -> {revision}")
            lock.references[eid] = LockedEntry(id=eid, kind=r.source.kind, repo=r.source.repo, ref=r.source.ref,
                                               revision=revision, retrieved=today)
    lock.generated = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    return lock


def _split(lock: Lock, ids: Iterable[str] | None, references: bool = True) -> tuple[list[str], list[str]]:
    """Split requested ids into witness ids and reference ids."""
    if not ids:
        return list(lock.witnesses), (list(lock.references) if references else [])
    ids = list(ids)
    unknown = [i for i in ids if i not in lock.witnesses and i not in lock.references]
    if unknown:
        raise ManifestError(f"not in the lock file: {', '.join(unknown)} (run `langstemma pin` first)")
    return [i for i in lock.witnesses if i in ids], [i for i in lock.references if i in ids]


def fetch(lock: Lock, cache_dir: str | Path, ids: Iterable[str] | None = None,
          references: bool = True, report: Report = _quiet) -> None:
    """Download locked files that are missing or damaged; clone references."""
    w_ids, r_ids = _split(lock, ids, references)
    for eid in w_ids:
        entry = lock.witnesses[eid]
        target = witness_dir(cache_dir, entry)
        for f in entry.files:
            dest = target / f.path
            if dest.exists() and sha256_file(dest) == f.sha256:
                continue
            download(f.url, dest, expected_sha256=f.sha256)
            report(f"{eid}: fetched {f.path}")
    for rid in r_ids:
        entry = lock.references[rid]
        if entry.kind == "git":
            clone_at(entry.repo, entry.revision, reference_dir(cache_dir, entry))
            report(f"{rid}: {entry.repo} at {entry.revision[:12]}")


@dataclass
class Problem:
    id: str
    path: str
    issue: str  # 'missing' or 'checksum'


def verify(lock: Lock, cache_dir: str | Path, ids: Iterable[str] | None = None) -> list[Problem]:
    """Check cached files against the lock without using the network.

    References cloned with git are checked for presence only; their
    revision is fixed by the clone itself.
    """
    w_ids, r_ids = _split(lock, ids)
    problems = []
    for eid in w_ids:
        entry = lock.witnesses[eid]
        target = witness_dir(cache_dir, entry)
        for f in entry.files:
            dest = target / f.path
            if not dest.exists():
                problems.append(Problem(eid, f.path, "missing"))
            elif sha256_file(dest) != f.sha256:
                problems.append(Problem(eid, f.path, "checksum"))
    for rid in r_ids:
        entry = lock.references[rid]
        if entry.kind == "git" and not (reference_dir(cache_dir, entry) / ".git").exists():
            problems.append(Problem(rid, ".", "missing"))
    return problems
