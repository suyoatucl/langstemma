"""Text scribes: ordered rules on the reading as a string.

Some steps between layers work on the written string before any
segmentation: Lexibank's value-to-form cleaning, the removal of tone
sandhi notation, the conversion of tone letters, or a dataset editor's own
normalisation of symbols. A text scribe models such a step as an ordered
list of rules. Each rule is either

- ``rule: "src > dst / left _ right"``, the rewrite syntax of the rule
  engine (classes in braces, ``#`` for the edge of a word), or
- ``regex: "..."`` with ``out: "..."``, a Python regular expression.

Every rule may carry a ``type`` (a variant type of the apparatus, such as
``TS`` for lost tone sandhi or ``NT`` for notation), a ``scope`` (a list of
doculects) and a ``note``. The projection records which rules changed the
reading, so that the pre-coder can say what the step did.

Rules run on the NFD form of the reading when ``normalise: NFD`` is set
(useful when a class of vowels must also match vowels with diacritics,
which NFC writes as single characters); the output is always NFC.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .engine import ScribeError, compile_rewrite


@dataclass(frozen=True)
class TextRule:
    id: str
    pattern: re.Pattern
    out: str
    type: str | None = None
    scope: frozenset[str] | None = None
    note: str | None = None

    def applies_to(self, doculect: str | None) -> bool:
        return self.scope is None or (doculect is not None and doculect in self.scope)


@dataclass
class TextProjection:
    text: str
    fired: list[str] = field(default_factory=list)  # ids of rules that changed the reading
    types: list[str] = field(default_factory=list)  # their types, in order, without repeats


@dataclass
class TextScribe:
    id: str
    version: str
    title: str = ""
    basis: str = ""
    rules: tuple[TextRule, ...] = ()
    normalise: str = "NFC"
    source: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any], source: str | None = None) -> "TextScribe":
        if d.get("kind", "text") != "text":
            raise ScribeError(f"{source or d.get('id')}: not a text scribe (kind {d.get('kind')!r})")
        classes = {k: str(v) for k, v in (d.get("classes") or {}).items()}
        normalise = str(d.get("normalise", "NFC"))
        if normalise not in ("NFC", "NFD"):
            raise ScribeError(f"normalise must be NFC or NFD, not {normalise!r}")
        rules = []
        for i, r in enumerate(d.get("rules") or []):
            rid = str(r.get("id") or r.get("rule") or r.get("regex") or i)
            if "regex" in r:
                body = str(r["regex"])
                for name, chars in classes.items():
                    body = body.replace("{" + name + "}", "[" + re.escape(chars) + "]")
                try:
                    pattern = re.compile(body)
                except re.error as e:
                    raise ScribeError(f"rule {rid!r}: {e}") from e
                out = str(r.get("out", ""))
            elif "rule" in r:
                pattern, out = compile_rewrite(str(r["rule"]), classes)
            else:
                raise ScribeError(f"rule {rid!r} needs 'rule' or 'regex'")
            scope = r.get("scope")
            rules.append(TextRule(rid, pattern, out, r.get("type"),
                                  None if scope in (None, "*") else frozenset(scope), r.get("note")))
        return cls(id=str(d["id"]), version=str(d.get("version", "0")), title=d.get("title", ""),
                   basis=d.get("basis", ""), rules=tuple(rules), normalise=normalise, source=source)

    @classmethod
    def load(cls, path: str | Path) -> "TextScribe":
        path = Path(path)
        return cls.from_dict(yaml.safe_load(path.read_text(encoding="utf-8")), source=str(path))

    @property
    def label(self) -> str:
        return f"{self.id}@{self.version}"

    def project(self, text: str, doculect: str | None = None) -> TextProjection:
        t = unicodedata.normalize(self.normalise, text)
        fired: list[str] = []
        types: list[str] = []
        for r in self.rules:
            if not r.applies_to(doculect):
                continue
            new = r.pattern.sub(r.out, t)
            if new != t:
                fired.append(r.id)
                if r.type and r.type not in types:
                    types.append(r.type)
                t = new
        return TextProjection(unicodedata.normalize("NFC", t), fired, types)
