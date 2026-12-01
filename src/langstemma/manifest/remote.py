"""Resolve revisions and download files.

Only the Python standard library and the ``git`` command are used, so
the proxy settings of the environment (``HTTPS_PROXY``) apply as usual.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

from .schema import ManifestError, Source

USER_AGENT = "langstemma/0.1 (research software; textual criticism of language datasets)"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
CHUNK = 1 << 20


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def resolve_revision(src: Source) -> str | None:
    """Turn a tag, branch or revision name into an immutable revision."""
    if src.kind in ("github", "git"):
        if src.ref and HEX40.match(src.ref):
            return src.ref
        url = f"https://github.com/{src.repo}"
        try:
            out = subprocess.run(
                ["git", "ls-remote", url, f"refs/tags/{src.ref}", f"refs/tags/{src.ref}^{{}}", f"refs/heads/{src.ref}"],
                check=True, capture_output=True, text=True, timeout=120).stdout
        except (subprocess.SubprocessError, OSError) as exc:
            raise ManifestError(f"cannot resolve {src.repo}@{src.ref}: {exc}") from exc
        refs = dict(reversed(line.split("\t")) for line in out.strip().splitlines() if "\t" in line)
        for name in (f"refs/tags/{src.ref}^{{}}", f"refs/tags/{src.ref}", f"refs/heads/{src.ref}"):
            if name in refs:
                return refs[name]
        raise ManifestError(f"{src.repo}: no tag or branch named {src.ref!r}")
    if src.kind == "huggingface-dataset":
        url = (f"https://huggingface.co/api/datasets/{src.repo}/revision/"
               f"{urllib.parse.quote(str(src.ref), safe='')}")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                sha = json.load(r).get("sha")
        except OSError as exc:
            raise ManifestError(f"cannot resolve dataset {src.repo}@{src.ref}: {exc}") from exc
        if not sha:
            raise ManifestError(f"dataset {src.repo}@{src.ref}: no revision in API response")
        return sha
    return None  # url sources have no revision


def file_url(src: Source, revision: str | None, path: str) -> str:
    quoted = urllib.parse.quote(path)
    if src.kind == "github":
        return f"https://raw.githubusercontent.com/{src.repo}/{revision}/{quoted}"
    if src.kind == "huggingface-dataset":
        return f"https://huggingface.co/datasets/{src.repo}/resolve/{revision}/{quoted}"
    if src.kind == "url":
        return src.base.rstrip("/") + "/" + quoted
    raise ManifestError(f"source kind {src.kind!r} has no per-file URLs")


def download(url: str, dest: str | Path, expected_sha256: str | None = None) -> tuple[str, int]:
    """Download ``url`` to ``dest`` atomically; return (sha256, size).

    When ``expected_sha256`` is given and does not match, nothing is
    written and :class:`ManifestError` is raised.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    h = hashlib.sha256()
    size = 0
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".part-")
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(req, timeout=300) as r:
            for block in iter(lambda: r.read(CHUNK), b""):
                h.update(block)
                size += len(block)
                out.write(block)
        digest = h.hexdigest()
        if expected_sha256 and digest != expected_sha256:
            raise ManifestError(f"checksum mismatch for {url}: expected {expected_sha256}, got {digest}")
        os.replace(tmp, dest)
        return digest, size
    except OSError as exc:
        raise ManifestError(f"download failed for {url}: {exc}") from exc
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def clone_at(repo: str, revision: str, dest: str | Path) -> None:
    """Shallow-clone ``repo`` at ``revision`` into ``dest`` (git sources)."""
    dest = Path(dest)
    if (dest / ".git").exists():
        head = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head == revision:
            return
        raise ManifestError(f"{dest} exists at {head}, expected {revision}; remove it and fetch again")
    tmp = Path(tempfile.mkdtemp(dir=dest.parent if dest.parent.exists() else None, prefix=".clone-"))
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1")
    try:
        for cmd in (["git", "init", "-q"],
                    ["git", "remote", "add", "origin", f"https://github.com/{repo}"],
                    ["git", "fetch", "-q", "--depth", "1", "origin", revision],
                    ["git", "checkout", "-q", "FETCH_HEAD"]):
            subprocess.run(cmd, cwd=tmp, check=True, env=env, timeout=1800)
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.replace(tmp, dest)
    except (subprocess.SubprocessError, OSError) as exc:
        raise ManifestError(f"cannot clone {repo}@{revision}: {exc}") from exc
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
