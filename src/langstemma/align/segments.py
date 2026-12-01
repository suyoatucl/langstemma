"""Pairwise alignment of symbol sequences and counting of correspondences.

Used to locate where a projected reading and an actual reading differ,
and to count correspondences when inducing a transcriber's habits. The
aligner is a plain Needleman-Wunsch with a small scoring scheme: identical
symbols score 2, two vowels or two consonants score 0, other pairs score
-1, and a gap costs 1.
"""

from __future__ import annotations

from collections import Counter
from typing import Callable, Iterable, Sequence

GAP = "-"
ASJP_VOWELS = set("ie3auoE")
MODIFIERS = set('*"~$')


def asjp_symbols(text: str) -> list[str]:
    """Split ASJP code into symbols; modifiers stay attached to the symbol before them."""
    out: list[str] = []
    for ch in text:
        if ch == " ":
            continue
        if ch in MODIFIERS and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def default_score(a: str, b: str) -> int:
    if a == b:
        return 2
    va, vb = a[:1] in ASJP_VOWELS, b[:1] in ASJP_VOWELS
    return 0 if va == vb else -1


def align(a: Sequence[str], b: Sequence[str], score: Callable[[str, str], int] = default_score,
          gap: int = -1) -> list[tuple[str, str]]:
    """Global alignment; returns pairs, with ``-`` for gaps."""
    n, m = len(a), len(b)
    s = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        s[i][0] = i * gap
    for j in range(1, m + 1):
        s[0][j] = j * gap
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s[i][j] = max(s[i - 1][j - 1] + score(a[i - 1], b[j - 1]), s[i - 1][j] + gap, s[i][j - 1] + gap)
    pairs: list[tuple[str, str]] = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and s[i][j] == s[i - 1][j - 1] + score(a[i - 1], b[j - 1]):
            pairs.append((a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif i > 0 and s[i][j] == s[i - 1][j] + gap:
            pairs.append((a[i - 1], GAP))
            i -= 1
        else:
            pairs.append((GAP, b[j - 1]))
            j -= 1
    return pairs[::-1]


def similarity(a: Sequence[str], b: Sequence[str]) -> float:
    """Share of aligned positions with identical symbols (0 to 1)."""
    if not a and not b:
        return 1.0
    pairs = align(a, b)
    return sum(1 for x, y in pairs if x == y) / len(pairs)


def correspondences(pairs: Iterable[tuple[Sequence[str], Sequence[str]]]) -> Counter:
    """Count non-identical aligned pairs over many (expected, actual) sequences."""
    counts: Counter = Counter()
    for a, b in pairs:
        for x, y in align(a, b):
            if x != y:
                counts[(x, y)] += 1
    return counts
