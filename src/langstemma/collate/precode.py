"""Automatic pre-coding of the loci of a collation.

Each locus receives one pre-code and a list of flags. The pre-code says
what the scribe models can tell about the difference; the reviewer
decides the final type.

Pre-codes, in the order they are tried:

``identical``
    The preset alone reproduces the downstream reading and nothing is lost.
``designed``
    The preset alone reproduces it; information is lost by design
    (flags: ``TD`` tone deleted, ``SM`` segments merged, ``RE`` re-expanded).
    For text scribes and other scribes without conventions, the flags are
    the types of the rules that changed the reading (for example ``TS``
    tone sandhi dropped, ``NT`` notation).
``habit``
    Only the transcriber's conventions reproduce it (flag ``CV`` lists them).
``misplaced``
    The downstream reading equals the expected reading of another concept
    of the same doculect (flag ``MP`` names it; ``adjacent`` when the two
    concepts are neighbours in the downstream list).
``affix``
    One reading has all the words of the other plus at least one more.
``residual``
    A difference in sounds that no rule explains (similarity of at least 0.5).
``different-word``
    Low similarity: probably another word.
``layer``
    Upstream and downstream are layers of one witness and differ.
``upstream-missing``
    The downstream has the locus and the upstream does not (not used when
    the upstream is an archetype sample, which covers checked loci only).

Further flags: ``SG`` spacing differs (not set for text scribes, which work on
unsegmented strings); ``SL`` the sets of synonyms differ.
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable

from ..align.loci import Locus, build_all_loci
from ..case import Case, Collation, SourceReader
from ..scribes.engine import Scribe, builtin_preset, loss_profile
from ..sounds import SoundProvider
from .project import Comparison, _norm, compare, load_conventions, scribe_for

PRECODES = ("identical", "designed", "habit", "misplaced", "affix", "residual", "different-word", "layer",
            "upstream-missing")
LOW = 0.5


@dataclass
class Precoded:
    locus: Locus
    precode: str
    comparison: Comparison | None = None
    flags: list[str] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)
    other_concept: str | None = None


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _words(text: str) -> list[str]:
    return [_nfc(w) for w in text.split() if w not in ("+", "_")]


def _matching_pair(c: Comparison) -> tuple[str, str] | None:
    for e in c.expected:
        for a in c.actual:
            if _norm(e) == _norm(a):
                return e, a
    return None


def _number(locus: Locus) -> int | None:
    for r in locus.downstream:
        if r.record.concept.isdigit():
            return int(r.record.concept)
    return None


def precode(case: Case, collation: Collation, reader: SourceReader, provider: SoundProvider | None,
            statuses: Iterable[str] = ("accepted", "candidate")) -> list[Precoded]:
    statuses = tuple(statuses)
    loci = build_all_loci(case, collation, reader)
    full, _, _ = compare(case, collation, reader, provider, statuses)
    spec = collation.scribe
    cs = scribe_for(case, collation, reader, provider, statuses)
    engine = cs.kind == "engine"
    internal = case.sources[collation.upstream.source].witness == case.sources[collation.downstream.source].witness
    out: list[Precoded] = []

    if engine:
        base, _, _ = compare(case, collation, reader, provider, ())
        base_scribe = Scribe.load(builtin_preset(spec["preset"]))
        full_scribe = cs
        # merges by doculect, from the upstream inventory and the preset alone
        inventories: dict[str, dict[str, int]] = defaultdict(dict)
        for c in full:
            inv = inventories[c.locus.doculect]
            for u in c.locus.upstream:
                for s in u.text.split():
                    if s not in ("+", "_"):
                        inv[s] = inv.get(s, 0) + 1
        merged: dict[str, dict[str, str]] = {}
        for doc, inv in inventories.items():
            merges, _ = loss_profile(base_scribe, provider, inv, doc)
            merged[doc] = {g: f"{g}>{m.output}({','.join(x for x, _ in m.inputs if x != g)})"
                           for m in merges for g, _ in m.inputs}
        # expected readings of every concept, for the misplacement test
        expected_by_doc: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        actual_of: dict[tuple[str, str], set[str]] = {}
        number_of: dict[tuple[str, str], int | None] = {}
        for c in full:
            number_of[c.locus.key] = _number(c.locus)
            actual_of[c.locus.key] = {_norm(a) for a in c.actual}
            for e in c.expected:
                expected_by_doc[c.locus.doculect][_norm(e)].add(c.locus.concept)
    else:
        base = full

    for i, c in enumerate(full):
        locus = c.locus
        p = Precoded(locus, "", c)
        pair = _matching_pair(c)
        # A text scribe works on unsegmented strings, so spacing says nothing there.
        if pair and _nfc(pair[0]) != _nfc(pair[1]) and cs.kind not in ("text", "chain"):
            p.flags.append("SG")
        if len({_norm(x) for x in c.expected}) != len({_norm(x) for x in c.actual}):
            p.flags.append("SL")
        if engine:
            b = base[i]
            if b.explained:
                up = next(u for u in locus.upstream
                          if _norm(base_scribe.project(u.text.split(), provider, locus.doculect).text)
                          in {_norm(a) for a in c.actual})
                proj = base_scribe.project(up.text.split(), provider, locus.doculect)
                if any(s.how == "dropped" for s in proj.steps):
                    p.flags.append("TD")
                sm = sorted({merged[locus.doculect][s.segment] for s in proj.steps
                             if s.segment in merged.get(locus.doculect, {})})
                p.flags += [f"SM:{x}" for x in sm]
                p.precode = "designed" if ("TD" in p.flags or sm) else "identical"
            elif c.explained:
                for u in locus.upstream:
                    proj = full_scribe.projection(u.text, locus.doculect)
                    if _norm(proj.text) in {_norm(a) for a in c.actual}:
                        p.rules = sorted({f"{s.segment}>{s.output}" for s in proj.steps if s.how == "convention"}
                                         | set(proj.rewrites))
                        break
                p.precode = "habit"
                p.flags.append("CV")
            else:
                others = set()
                for a in c.actual:
                    others |= expected_by_doc[locus.doculect].get(_norm(a), set())
                others.discard(locus.concept)
                # Prefer a concept whose own downstream reading is the same form: the form then
                # stands in two rows of the downstream witness.
                mine = {_norm(a) for a in c.actual}
                same = {o for o in others if actual_of.get((locus.doculect, o), set()) & mine}
                if others:
                    other = sorted(same or others, key=lambda x: (int(x) if x.isdigit() else 0, x))[0]
                    p.precode, p.other_concept = "misplaced", other
                    n1, n2 = number_of.get(locus.key), number_of.get((locus.doculect, other))
                    p.flags.append(f"MP:{other}" + (":adjacent" if n1 and n2 and abs(n1 - n2) == 1 else ""))
                elif _affix(c):
                    p.precode = "affix"
                else:
                    p.precode = "residual" if c.similarity >= LOW else "different-word"
        else:
            if c.explained:
                mine = {_norm(a) for a in c.actual}
                tr = next((t for t in (cs.traced(u.text, locus.doculect) for u in locus.upstream)
                           if _norm(t.text) in mine), None)
                if tr is not None:
                    p.flags += [f for f in tr.flags if f not in p.flags]
                    p.rules = list(tr.rules)
                p.precode = "designed" if tr is not None and tr.flags else "identical"
            elif internal:
                p.precode = "layer"
            elif _affix(c):
                p.precode = "affix"
            else:
                p.precode = "residual" if c.similarity >= LOW else "different-word"
        out.append(p)

    # An archetype sample covers only the loci that were checked in the printed
    # source, so a locus outside it is unchecked, not missing upstream.
    if case.sources[collation.upstream.source].adapter != "archetype":
        for locus in loci.only_downstream:
            out.append(Precoded(locus, "upstream-missing"))
    return out


def _affix(c: Comparison) -> bool:
    """One reading has all the words of the other plus at least one more.

    Words are the units between spaces (for Sinitic data, syllables). A
    difference inside a word, such as one extra symbol, is not an affix.
    """
    for e in c.expected:
        for a in c.actual:
            we, wa = set(_words(e)), set(_words(a))
            if we and wa and we != wa and (we < wa or wa < we):
                return True
    return False


__all__ = ["LOW", "PRECODES", "Precoded", "precode", "load_conventions"]
