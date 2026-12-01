"""Phonetic information about segments, used by scribe models.

A scribe model needs to know what kind of sound a segment is (consonant,
vowel, diphthong, tone, boundary marker) and which features it has. The
:class:`CLTSProvider` reads this from the CLTS catalogue (BIPA). The
:class:`TableProvider` takes a plain mapping and is used in tests.

Features are the words of the BIPA sound name, for example
``aspirated voiceless alveolar sibilant affricate consonant``.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Protocol

KINDS = ("consonant", "vowel", "diphthong", "tone", "marker", "unknown")


@dataclass(frozen=True)
class SoundInfo:
    grapheme: str
    kind: str  # one of KINDS
    features: frozenset[str] = frozenset()
    parts: tuple["SoundInfo", ...] = ()  # the two vowels of a diphthong
    bipa: str | None = None  # the normalised BIPA grapheme, when the provider knows it

    def has(self, *words: str) -> bool:
        return all(w in self.features for w in words)

    @property
    def normalised(self) -> str:
        return self.bipa or self.grapheme


class SoundProvider(Protocol):
    def __call__(self, grapheme: str) -> SoundInfo: ...


def _features(name: str) -> frozenset[str]:
    return frozenset(w for w in name.split() if w not in ("consonant", "vowel", "diphthong", "tone"))


class TableProvider:
    """A provider backed by a mapping ``grapheme -> (kind, name)``.

    Boundary markers ``+``, ``_`` and ``#`` are recognised without an entry.
    Diphthongs are given as ``("diphthong", "a i")``: the second value lists
    the graphemes of the two parts, which must also be in the table.
    """

    def __init__(self, table: Mapping[str, tuple[str, str]],
                 classes: Mapping[str, Mapping[str, str]] | None = None):
        self.table = dict(table)
        self.classes = {k: dict(v) for k, v in (classes or {}).items()}  # system -> grapheme -> class

    def soundclass(self, system: str):
        if system not in self.classes:
            raise KeyError(f"no sound-class table {system!r}")
        table = self.classes[system]
        return lambda grapheme: table.get(grapheme)

    def __call__(self, grapheme: str) -> SoundInfo:
        if grapheme in ("+", "_", "#"):
            return SoundInfo(grapheme, "marker")
        if grapheme not in self.table:
            return SoundInfo(grapheme, "unknown")
        kind, name = self.table[grapheme]
        if kind == "diphthong":
            parts = tuple(self(p) for p in name.split())
            return SoundInfo(grapheme, kind, frozenset(), parts)
        return SoundInfo(grapheme, kind, _features(name))


class CLTSProvider:
    """A provider backed by CLTS (``pyclts``) and its BIPA system."""

    def __init__(self, clts_dir: str | Path):
        from pyclts import CLTS  # imported here so that tests can run without CLTS data

        self._clts = CLTS(str(clts_dir))
        self._bipa = self._clts.bipa
        self._lookup = lru_cache(maxsize=None)(self._resolve)

    def __call__(self, grapheme: str) -> SoundInfo:
        return self._lookup(grapheme)

    def _resolve(self, grapheme: str) -> SoundInfo:
        snd = self._bipa[grapheme]
        kind = type(snd).__name__.lower()
        if kind == "marker":
            return SoundInfo(grapheme, "marker")
        if kind == "diphthong":
            parts = (self(str(snd.from_sound)), self(str(snd.to_sound)))
            return SoundInfo(grapheme, "diphthong", frozenset(), parts, str(snd))
        if kind in ("consonant", "vowel", "tone"):
            return SoundInfo(grapheme, kind, _features(str(snd.name)), (), str(snd))
        return SoundInfo(grapheme, "unknown")

    def soundclass(self, system: str):
        """A function from a grapheme to its class in a CLTS sound-class system (or None)."""
        model = self._clts.soundclass(system)

        @lru_cache(maxsize=None)
        def classify(grapheme: str) -> str | None:
            snd = self._bipa[grapheme]
            if type(snd).__name__ in ("UnknownSound", "Marker"):
                return None
            try:
                return model[snd]
            except (KeyError, ValueError):
                return None

        return classify


def find_clts(cache_dir: str | Path, lock) -> Path:
    """Locate the CLTS clone that ``langstemma fetch`` placed in the cache."""
    from .manifest import reference_dir

    entry = lock.references.get("clts")
    if entry is None:
        raise FileNotFoundError("CLTS is not in the lock file; run `langstemma pin clts`")
    path = reference_dir(cache_dir, entry)
    if not (path / "pkg").exists():
        raise FileNotFoundError(f"CLTS data not found at {path}; run `langstemma fetch clts`")
    return path


def _is_mark(ch: str) -> bool:
    """A combining mark or a modifier letter that belongs to the preceding symbol.

    Chao tone letters (U+02E5 to U+02E9) are modifier symbols too, but they
    stand on their own as tones.
    """
    return unicodedata.category(ch) in ("Mn", "Me", "Lm") or ch == "\u02de"


def tokenise(chunk: str, provider: SoundProvider, max_len: int = 7) -> list[str]:
    """Split an unsegmented string into the longest sounds the provider knows.

    At each position the longest known substring (up to ``max_len``
    characters) is taken, provided it does not leave a combining mark or a
    modifier letter behind. A character that starts no known sound is kept
    on its own, with the marks that follow it.
    """
    out: list[str] = []
    i, n = 0, len(chunk)
    while i < n:
        taken = None
        for length in range(min(max_len, n - i), 0, -1):
            cand = chunk[i:i + length]
            if i + length < n and _is_mark(chunk[i + length]):
                continue
            if provider(cand).kind != "unknown":
                taken = cand
                break
        if taken is None:
            j = i + 1
            while j < n and _is_mark(chunk[j]):
                j += 1
            taken = chunk[i:j]
        out.append(taken)
        i += len(taken)
    return out


def inventory(segment_lists: Iterable[Iterable[str]]) -> dict[str, int]:
    """Count segments, ignoring boundary markers."""
    counts: dict[str, int] = {}
    for segs in segment_lists:
        for s in segs:
            if s not in ("+", "_", "#"):
                counts[s] = counts.get(s, 0) + 1
    return counts
