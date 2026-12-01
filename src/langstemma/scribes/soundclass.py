"""Sound-class scribes: each segment is written as its class.

A sound-class system groups sounds into broad classes (for example the
Dolgopolsky or SCA classes). A downstream witness that keeps only such
classes, or a comparison that should ignore finer differences, can be
modelled with these scribes. The classes come from CLTS through the sound
provider, so the system is fixed by the CLTS version in the lock file.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import yaml

from ..sounds import SoundProvider, tokenise
from .engine import BOUNDARIES, ScribeError

SYSTEMS = ("sca", "dolgo", "asjp", "cv", "art")


@dataclass
class ClassProjection:
    text: str
    unknown: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)


@dataclass
class SoundClassScribe:
    id: str
    version: str
    system: str
    title: str = ""
    basis: str = ""
    drop: frozenset[str] = frozenset({"tone"})
    unknown_symbol: str = "?"
    source: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any], source: str | None = None) -> "SoundClassScribe":
        if d.get("kind") != "soundclass":
            raise ScribeError(f"{source or d.get('id')}: not a sound-class scribe")
        system = str(d.get("system", ""))
        if system not in SYSTEMS:
            raise ScribeError(f"unknown sound-class system {system!r}; use one of {', '.join(SYSTEMS)}")
        return cls(id=str(d["id"]), version=str(d.get("version", "0")), system=system,
                   title=d.get("title", ""), basis=d.get("basis", ""),
                   drop=frozenset(d.get("drop", ["tone"]) or ()), source=source)

    @classmethod
    def load(cls, path: str | Path) -> "SoundClassScribe":
        path = Path(path)
        return cls.from_dict(yaml.safe_load(path.read_text(encoding="utf-8")), source=str(path))

    @property
    def label(self) -> str:
        return f"{self.id}@{self.version}"

    def project(self, chunks: Sequence[str], provider: SoundProvider) -> ClassProjection:
        classify = provider.soundclass(self.system)  # type: ignore[attr-defined]
        words: list[list[str]] = [[]]
        unknown: list[str] = []
        dropped: list[str] = []
        for chunk in chunks:
            if chunk in BOUNDARIES:
                words.append([])
                continue
            info = provider(chunk)
            pieces = [chunk] if info.kind != "unknown" else tokenise(chunk, provider)
            for seg in pieces:
                kind = provider(seg).kind
                if kind == "marker":
                    words.append([])
                    continue
                if kind in self.drop:
                    dropped.append(seg)
                    continue
                c = classify(seg) if kind != "unknown" else None
                if c is None:
                    unknown.append(seg)
                    c = self.unknown_symbol
                words[-1].append(c)
            if info.kind == "unknown" and len(pieces) > 1:
                words.append([])  # an unsegmented chunk is a word of its own
        return ClassProjection(" ".join("".join(w) for w in words if w), unknown, dropped)
