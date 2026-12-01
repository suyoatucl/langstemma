"""The rule engine for scribe models.

A scribe model converts a sequence of BIPA segments into a target code. It
is read from YAML and applies five layers of rules:

1. kinds of segment to drop (for example tones);
2. modifiers: features written as extra symbols (aspiration as ``h``,
   nasalisation as ``*``) or dropped (length);
3. mapping rules: the base sound to one output symbol, first match wins;
   conventions of a transcriber can override these, limited to doculects;
4. rewrites: ordered rules with context on the output of each word,
   written ``src > dst / left _ right``;
5. format: the symbol written between segments and for word boundaries.

Three options serve presets that keep IPA rather than convert it:
``default: grapheme`` writes a sound that no rule covers as its BIPA
grapheme (so tones and diphthongs pass through); ``separator`` is written
between the segments of a word; ``tokenise: true`` splits a string that is
not segmented into the longest sounds the provider knows.

Every projection keeps a trace, so each output symbol can be explained.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

import yaml

from ..sounds import SoundInfo, SoundProvider, tokenise

BOUNDARIES = ("+", "_", "#")


class ScribeError(ValueError):
    pass


@dataclass(frozen=True)
class Condition:
    """Matches a sound by features (``all``, ``none``) or by exact grapheme."""

    all: frozenset[str] = frozenset()
    none: frozenset[str] = frozenset()
    grapheme: str | None = None

    def matches_features(self, features: frozenset[str]) -> bool:
        return self.all <= features and not (self.none & features)


@dataclass(frozen=True)
class MapRule:
    when: Condition
    out: str
    kind: str = "consonant"  # consonant, vowel or any
    scope: frozenset[str] | None = None  # doculects; None means all
    origin: str = "preset"  # preset or convention
    note: str | None = None

    def applies_to(self, doculect: str | None) -> bool:
        return self.scope is None or (doculect is not None and doculect in self.scope)


@dataclass(frozen=True)
class Modifier:
    feature: str
    prepend: str = ""
    append: str = ""


@dataclass(frozen=True)
class Rewrite:
    rule: str
    pattern: re.Pattern
    target: str
    scope: frozenset[str] | None = None
    origin: str = "preset"
    note: str | None = None

    def applies_to(self, doculect: str | None) -> bool:
        return self.scope is None or (doculect is not None and doculect in self.scope)


@dataclass
class Step:
    """How one input segment was written."""

    segment: str
    output: str
    how: str  # 'dropped', 'boundary', 'preset', 'convention', 'unknown', 'diphthong', 'kept'


@dataclass
class Projection:
    text: str
    words: list[str]
    steps: list[Step] = field(default_factory=list)
    rewrites: list[str] = field(default_factory=list)  # rules that changed the output

    @property
    def unknown(self) -> list[str]:
        return [s.segment for s in self.steps if s.how == "unknown"]


def _cond(d: dict[str, Any]) -> Condition:
    return Condition(all=frozenset(d.get("all", ())), none=frozenset(d.get("none", ())),
                     grapheme=d.get("grapheme"))


def _scope(d: dict[str, Any]) -> frozenset[str] | None:
    s = d.get("scope")
    return None if s in (None, "*") else frozenset(s)


def compile_rewrite(rule: str, classes: dict[str, str]) -> tuple[re.Pattern, str]:
    """Compile ``src > dst / left _ right`` (``->`` also accepted)."""
    m = re.fullmatch(r"\s*(\S+)\s*(?:->|>)\s*(\S*)\s*(?:/\s*(\S*)\s*_\s*(\S*)\s*)?", rule)
    if not m:
        raise ScribeError(f"cannot parse rewrite {rule!r}")
    src, dst, left, right = m.group(1), m.group(2), m.group(3) or "", m.group(4) or ""
    if dst == "0":
        dst = ""

    def part(ctx: str, side: str) -> str:
        if not ctx:
            return ""
        if ctx == "#":
            return "^" if side == "left" else "$"
        cm = re.fullmatch(r"\{(\w+)\}", ctx)
        if cm:
            if cm.group(1) not in classes:
                raise ScribeError(f"unknown class {ctx} in {rule!r}")
            body = "[" + re.escape(classes[cm.group(1)]) + "]"
        else:
            body = re.escape(ctx)
        return f"(?<={body})" if side == "left" else f"(?={body})"

    return re.compile(part(left, "left") + re.escape(src) + part(right, "right")), dst


@dataclass
class Scribe:
    id: str
    version: str
    title: str = ""
    basis: str = ""
    drop: frozenset[str] = frozenset({"tone"})
    boundary: str = " "
    unknown: str = "?"
    default: str | None = None  # 'grapheme': write uncovered sounds as their BIPA grapheme
    separator: str = ""  # written between the segments of a word
    tokenise: bool = False  # split unsegmented strings into known sounds
    modifiers: tuple[Modifier, ...] = ()
    rules: tuple[MapRule, ...] = ()
    overrides: tuple[MapRule, ...] = ()
    rewrites: tuple[Rewrite, ...] = ()
    classes: dict[str, str] = field(default_factory=dict)
    source: str | None = None

    # ----- loading -------------------------------------------------------

    @classmethod
    def from_dict(cls, d: dict[str, Any], source: str | None = None) -> "Scribe":
        classes = {k: str(v) for k, v in (d.get("classes") or {}).items()}
        rules = []
        for kind in ("consonants", "vowels"):
            for r in d.get(kind) or []:
                rules.append(MapRule(when=_cond(r), out=str(r["out"]), kind=kind[:-1], note=r.get("note")))
        mods = tuple(Modifier(feature=m["feature"], prepend=str(m.get("prepend", "")),
                              append=str(m.get("append", ""))) for m in d.get("modifiers") or [])
        default = d.get("default")
        if default not in (None, "grapheme"):
            raise ScribeError(f"unknown default {default!r}; use 'grapheme' or leave it out")
        drop = d.get("drop", ["tone"])
        scribe = cls(id=str(d["id"]), version=str(d.get("version", "0")), title=d.get("title", ""),
                     basis=d.get("basis", ""), drop=frozenset(drop or ()),
                     boundary=str(d.get("boundary", " ")), unknown=str(d.get("unknown", "?")),
                     default=default, separator=str(d.get("separator", "")),
                     tokenise=bool(d.get("tokenise", False)),
                     modifiers=mods, rules=tuple(rules), classes=classes, source=source)
        return scribe.with_conventions(d.get("conventions") or {}, origin="preset")

    @classmethod
    def load(cls, path: str | Path) -> "Scribe":
        path = Path(path)
        return cls.from_dict(yaml.safe_load(path.read_text(encoding="utf-8")), source=str(path))

    def with_conventions(self, d: dict[str, Any], origin: str = "convention") -> "Scribe":
        """Return a copy with extra overrides and rewrites (for example a transcriber's habits)."""
        overrides = list(self.overrides)
        for r in d.get("overrides") or []:
            kind = r.get("kind", "any")
            overrides.append(MapRule(when=_cond(r), out=str(r["out"]), kind=kind, scope=_scope(r),
                                     origin=origin, note=r.get("note")))
        rewrites = list(self.rewrites)
        classes = dict(self.classes)
        classes.update({k: str(v) for k, v in (d.get("classes") or {}).items()})
        for r in d.get("rewrites") or []:
            pattern, target = compile_rewrite(r["rule"], classes)
            rewrites.append(Rewrite(rule=r["rule"], pattern=pattern, target=target, scope=_scope(r),
                                    origin=origin, note=r.get("note")))
        return Scribe(id=self.id, version=self.version, title=self.title, basis=self.basis, drop=self.drop,
                      boundary=self.boundary, unknown=self.unknown, default=self.default,
                      separator=self.separator, tokenise=self.tokenise, modifiers=self.modifiers,
                      rules=self.rules, overrides=tuple(overrides), rewrites=tuple(rewrites), classes=classes,
                      source=self.source)

    # ----- projection ----------------------------------------------------

    def _base(self, info: SoundInfo, features: frozenset[str], doculect: str | None) -> tuple[str, str] | None:
        for r in self.overrides:
            if r.kind in (info.kind, "any") and r.applies_to(doculect) and r.when.grapheme is None \
                    and r.when.matches_features(features):
                return r.out, r.origin
        for r in self.rules:
            if r.kind == info.kind and r.when.grapheme is None and r.when.matches_features(features):
                return r.out, r.origin
        return None

    def write(self, info: SoundInfo, doculect: str | None = None) -> tuple[str, str]:
        """Write one sound; return (output, how)."""
        if info.kind in self.drop:
            return "", "dropped"
        for r in self.overrides:  # whole-segment conventions by grapheme come first
            if r.when.grapheme is not None and r.when.grapheme == info.grapheme and r.applies_to(doculect):
                return r.out, r.origin
        keep = self.default == "grapheme"
        if info.kind == "diphthong":
            if keep and not self.rules and not any(r.when.grapheme is None for r in self.overrides):
                return info.normalised, "kept"
            outs = [self.write(p, doculect) for p in info.parts]
            hows = {h for _, h in outs}
            how = "unknown" if "unknown" in hows else "convention" if "convention" in hows else "diphthong"
            return "".join(o for o, _ in outs), how
        if info.kind not in ("consonant", "vowel"):
            if keep and info.kind == "tone":
                return info.normalised, "kept"
            return self.unknown, "unknown"
        features, prepend, append = info.features, "", ""
        for m in self.modifiers:
            if m.feature in features:
                features = features - {m.feature}
                prepend, append = prepend + m.prepend, append + m.append
        base = self._base(info, features, doculect)
        if base is None:
            if keep:
                return info.normalised, "kept"
            return self.unknown, "unknown"
        return prepend + base[0] + append, base[1]

    def segments(self, chunks: Sequence[str], provider: SoundProvider) -> list[str]:
        """The input segments; with ``tokenise``, unknown chunks are split into known sounds."""
        if not self.tokenise:
            return list(chunks)
        out: list[str] = []
        for c in chunks:
            if c in BOUNDARIES or provider(c).kind != "unknown":
                out.append(c)
            else:
                out.extend(tokenise(c, provider))
        return out

    def project(self, segments: Sequence[str], provider: SoundProvider, doculect: str | None = None) -> Projection:
        steps: list[Step] = []
        words: list[list[str]] = [[]]
        if self.tokenise:
            # a space between unsegmented syllables or words is a boundary
            chunks: list[str] = []
            for c in segments:
                if chunks and c not in BOUNDARIES and chunks[-1] not in BOUNDARIES \
                        and provider(c).kind == "unknown" and provider(chunks[-1]).kind == "unknown":
                    chunks.append("+")
                chunks.append(c)
            segments = self.segments(chunks, provider)
        for seg in segments:
            if seg in BOUNDARIES:
                steps.append(Step(seg, self.boundary, "boundary"))
                if words[-1]:
                    words.append([])
                continue
            info = provider(seg)
            if info.kind == "marker":
                steps.append(Step(seg, self.boundary, "boundary"))
                if words[-1]:
                    words.append([])
                continue
            out, how = self.write(info, doculect)
            steps.append(Step(seg, out, how))
            if out:
                words[-1].append(out)
        texts, fired = [], []
        for w in words:
            if not w:
                continue
            text = self.separator.join(w)
            for rw in self.rewrites:
                if rw.applies_to(doculect):
                    new = rw.pattern.sub(rw.target, text)
                    if new != text:
                        fired.append(rw.rule)
                        text = new
            texts.append(text)
        return Projection(text=self.boundary.join(texts), words=texts, steps=steps, rewrites=fired)

    # ----- checks ----------------------------------------------------------

    def rewrite_conflicts(self) -> list[str]:
        """Pairs of rewrites where an earlier rule feeds a later one."""
        notes = []
        for i, a in enumerate(self.rewrites):
            for b in self.rewrites[i + 1:]:
                src_b = b.rule.split(">")[0].strip().rstrip("-")
                if a.target and src_b and src_b in a.target:
                    notes.append(f"'{a.rule}' feeds '{b.rule}'")
        return notes


@dataclass
class Merge:
    output: str
    inputs: list[tuple[str, int]]  # grapheme and frequency, most frequent first


def loss_profile(scribe: Scribe, provider: SoundProvider, inventory: dict[str, int],
                 doculect: str | None = None) -> tuple[list[Merge], list[tuple[str, int]]]:
    """Distinctions the scribe merges, given the segments found upstream.

    Returns the merges (one output written for several inputs) and the
    dropped segments (written as nothing, such as tones).
    """
    by_out: dict[str, list[tuple[str, int]]] = {}
    dropped = []
    for seg, n in inventory.items():
        out, how = scribe.write(provider(seg), doculect)
        if how == "dropped":
            dropped.append((seg, n))
            continue
        by_out.setdefault(out, []).append((seg, n))
    merges = [Merge(o, sorted(v, key=lambda x: -x[1])) for o, v in by_out.items() if len(v) > 1]
    merges.sort(key=lambda m: -sum(n for _, n in m.inputs))
    return merges, sorted(dropped, key=lambda x: -x[1])


def builtin_preset(name: str) -> Path:
    path = Path(__file__).parent / "presets" / f"{name}.yaml"
    if not path.exists():
        raise ScribeError(f"no preset named {name!r}")
    return path


def preset_names() -> list[str]:
    return sorted(p.stem for p in (Path(__file__).parent / "presets").glob("*.yaml"))


def iter_unknown(projections: Iterable[Projection]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for p in projections:
        for s in p.unknown:
            counts[s] = counts.get(s, 0) + 1
    return counts
