"""Project upstream readings through a scribe model and compare.

For every locus of a collation, each upstream reading is projected with
the collation's scribe model. The locus is *explained* when one projected
reading equals one downstream reading. Spaces are ignored in the
comparison; differences in spacing are reported later as segmentation.
"""

from __future__ import annotations

import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

import yaml

from ..align.loci import Locus, build_loci
from ..align.segments import asjp_symbols, correspondences, similarity
from ..case import Case, CaseError, Collation, SourceReader
from ..scribes.engine import Scribe, ScribeError, builtin_preset
from ..scribes.profile import ProfileScribe
from ..scribes.soundclass import SoundClassScribe
from ..scribes.text import TextScribe
from ..sounds import SoundProvider

STATUSES = ("accepted", "candidate", "proposed", "rejected")  # proposed and rejected are not used by default


def load_conventions(path: str | Path, statuses: Iterable[str] = ("accepted", "candidate")) -> dict[str, Any]:
    """Read a conventions file and keep entries with the given review status."""
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    keep = set(statuses)
    for key in ("overrides", "rewrites"):
        entries = d.get(key) or []
        bad = [e for e in entries if e.get("status", "candidate") not in STATUSES]
        if bad:
            raise CaseError(f"{path}: unknown status in {key}: {bad[0]}")
        d[key] = [e for e in entries if e.get("status", "candidate") in keep]
    return d


@dataclass
class Comparison:
    locus: Locus
    expected: list[str]
    actual: list[str]
    explained: bool
    best_expected: str
    best_actual: str
    similarity: float
    unknown: list[str] = field(default_factory=list)


def _norm(text: str) -> str:
    """Remove spaces and boundary markers, and use NFC, before comparing."""
    return unicodedata.normalize("NFC", "".join(t for t in text.split() if t not in ("+", "_")))


@dataclass
class Trace:
    """What a scribe did to one reading."""

    text: str
    unknown: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)  # variant types of designed changes (TD, TS, SM, NT, RE)
    rules: list[str] = field(default_factory=list)  # rules that changed the reading


@dataclass
class CaseScribe:
    """The scribe model of a collation, ready to run on upstream readings."""

    label: str
    run: Callable[[str, str], tuple[str, list[str]]]
    projection: Callable[[str, str], Any] | None = None  # full trace, for rule-engine scribes
    kind: str = "identity"  # engine, text, soundclass, profile, identity or chain
    trace: Callable[[str, str], Trace] | None = None

    def traced(self, text: str, doculect: str) -> Trace:
        if self.trace is not None:
            return self.trace(text, doculect)
        out, unknown = self.run(text, doculect)
        return Trace(out, unknown)


SCRIBE_KEYS = ("preset", "text", "soundclass", "profile", "identity", "chain")


def load_preset(name: str) -> dict[str, Any]:
    """Read a built-in preset; its ``kind`` is engine (the default), text or soundclass."""
    d = yaml.safe_load(builtin_preset(name).read_text(encoding="utf-8")) or {}
    d.setdefault("kind", "engine")
    return d


def scribe_kind(spec: dict[str, Any]) -> str:
    if "chain" in spec:
        return "chain"
    if "preset" in spec:
        return load_preset(spec["preset"])["kind"]
    for key in ("text", "soundclass", "profile"):
        if key in spec:
            return key
    if spec.get("identity"):
        return "identity"
    raise CaseError(f"scribe needs one of {', '.join(SCRIBE_KEYS)}: {spec}")


def needs_provider(spec: dict[str, Any]) -> bool:
    """Whether a scribe needs a sound provider (CLTS)."""
    if "chain" in spec:
        return any(needs_provider(s) for s in spec["chain"])
    return scribe_kind(spec) in ("engine", "soundclass")


def scribe_for(case: Case, collation: Collation, reader: SourceReader, provider: SoundProvider | None,
               statuses: Iterable[str] = ("accepted", "candidate")) -> CaseScribe:
    """Build the scribe model named in a collation."""
    try:
        return _build(case, collation.scribe, reader, provider, tuple(statuses))
    except (CaseError, ScribeError) as e:
        raise CaseError(f"collation {collation.id!r}: {e}") from e


def _build(case: Case, spec: dict[str, Any], reader: SourceReader, provider: SoundProvider | None,
           statuses: tuple[str, ...]) -> CaseScribe:
    kind = scribe_kind(spec)
    if kind in ("engine", "soundclass") and provider is None:
        raise CaseError(f"a {kind} scribe needs a sound provider (CLTS)")
    if kind == "chain":
        parts = [_build(case, s, reader, provider, statuses) for s in spec["chain"]]

        def trace_chain(text: str, doculect: str) -> Trace:
            out = Trace(text)
            for part in parts:
                t = part.traced(out.text, doculect)
                out = Trace(t.text, out.unknown + t.unknown, out.flags + [f for f in t.flags if f not in out.flags],
                            out.rules + t.rules)
            return out

        return CaseScribe(" | ".join(p.label for p in parts), lambda x, d: _pair(trace_chain(x, d)), None,
                          "chain", trace_chain)
    if kind == "engine":
        scribe = Scribe.load(builtin_preset(spec["preset"]))
        for conv in spec.get("conventions") or []:
            scribe = scribe.with_conventions(load_conventions(case.directory / conv, statuses))

        def projection(text: str, doculect: str):
            return scribe.project(text.split(), provider, doculect)

        def trace_engine(text: str, doculect: str) -> Trace:
            p = projection(text, doculect)
            flags = ["TD"] if any(s.how == "dropped" for s in p.steps) else []
            rules = sorted({f"{s.segment}>{s.output}" for s in p.steps if s.how == "convention"} | set(p.rewrites))
            return Trace(p.text, p.unknown, flags, rules)

        return CaseScribe(f"{scribe.id}@{scribe.version}", lambda x, d: _pair(trace_engine(x, d)), projection,
                          "engine", trace_engine)
    if spec.get("conventions"):
        raise CaseError("conventions can only be added to a rule-engine preset")
    if kind == "text":
        path = builtin_preset(spec["preset"]) if "preset" in spec else case.directory / spec["text"]
        ts = TextScribe.load(path)

        def trace_text(text: str, doculect: str) -> Trace:
            p = ts.project(text, doculect)
            return Trace(p.text, [], p.types, p.fired)

        return CaseScribe(ts.label, lambda x, d: _pair(trace_text(x, d)), None, "text", trace_text)
    if kind == "soundclass":
        if "preset" in spec:
            sc = SoundClassScribe.load(builtin_preset(spec["preset"]))
        else:
            sc = SoundClassScribe.from_dict({"kind": "soundclass", "id": f"soundclass-{spec['soundclass']}",
                                             "system": spec["soundclass"]})

        def trace_class(text: str, doculect: str) -> Trace:
            p = sc.project(text.split(), provider)
            return Trace(p.text, p.unknown, (["TD"] if p.dropped else []) + ["SM"], [])

        return CaseScribe(sc.label, lambda x, d: _pair(trace_class(x, d)), None, "soundclass", trace_class)
    if kind == "profile":
        prof = spec["profile"]
        root = reader.witness_root(case.sources[prof["source"]])
        profile = ProfileScribe(root / prof["path"], id=f"profile:{prof['source']}:{prof['path']}")

        def trace_profile(text: str, doculect: str) -> Trace:
            return Trace(profile.project(text), [], ["RE"], [])

        return CaseScribe(profile.id, lambda x, d: _pair(trace_profile(x, d)), None, "profile", trace_profile)
    return CaseScribe("identity", lambda text, doculect: (text, []), None, "identity",
                      lambda text, doculect: Trace(text))


def _pair(t: Trace) -> tuple[str, list[str]]:
    return t.text, t.unknown


def compare(case: Case, collation: Collation, reader: SourceReader, provider: SoundProvider | None,
            statuses: Iterable[str] = ("accepted", "candidate")) -> tuple[list[Comparison], Counter, str]:
    cs = scribe_for(case, collation, reader, provider, statuses)
    run, label = cs.run, cs.label
    loci, skipped = build_loci(case, collation, reader)
    out = []
    for locus in loci:
        projected = [run(u.text, locus.doculect) for u in locus.upstream]
        expected = [p for p, _ in projected]
        unknown = sorted({s for _, unk in projected for s in unk})
        actual = [d.text for d in locus.downstream]
        exp_n, act_n = {_norm(e) for e in expected}, {_norm(a) for a in actual}
        explained = bool(exp_n & act_n)
        best = max(((e, a) for e in expected for a in actual),
                   key=lambda p: similarity(asjp_symbols(p[0]), asjp_symbols(p[1])))
        out.append(Comparison(locus, expected, actual, explained, best[0], best[1],
                              similarity(asjp_symbols(best[0]), asjp_symbols(best[1])), unknown))
    return out, skipped, label


@dataclass
class Summary:
    loci: int
    explained: int
    by_doculect: dict[str, tuple[int, int]]
    unknown: Counter
    residual_correspondences: dict[str, Counter]
    low_similarity: list[Comparison]
    identical: int = 0  # loci whose expected and actual readings are the same sets (stricter than `explained`)

    @property
    def rate(self) -> float:
        return self.explained / self.loci if self.loci else 0.0


def summarise(comparisons: list[Comparison], low: float = 0.5) -> Summary:
    by_doc: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    unknown: Counter = Counter()
    pairs: dict[str, list] = defaultdict(list)
    lows = []
    for c in comparisons:
        by_doc[c.locus.doculect][1] += 1
        if c.explained:
            by_doc[c.locus.doculect][0] += 1
            continue
        unknown.update(c.unknown)
        if c.similarity >= low:
            pairs[c.locus.doculect].append((asjp_symbols(c.best_expected), asjp_symbols(c.best_actual)))
        else:
            lows.append(c)
    identical = sum(1 for c in comparisons if {_norm(e) for e in c.expected} == {_norm(a) for a in c.actual})
    return Summary(loci=len(comparisons), explained=sum(1 for c in comparisons if c.explained),
                   identical=identical,
                   by_doculect={k: (v[0], v[1]) for k, v in sorted(by_doc.items())}, unknown=unknown,
                   residual_correspondences={k: correspondences(v) for k, v in pairs.items()},
                   low_similarity=lows)
