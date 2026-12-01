"""Case files: one textual tradition and how to collate it.

``cases/<id>/case.yaml`` names the sources (witness layers read through an
adapter), maps each source's doculects to shared doculect ids, and lists
the collations. A collation compares an upstream layer with a downstream
layer through a scribe model. The upstream layer may be a collateral
witness that stands in for the printed source when the source itself is
not digitised; the case notes say so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import yaml

from .adapters import AdapterError, Record
from .adapters import archetype as archetype_adapter
from .adapters import asjp as asjp_adapter
from .adapters import tabular as tabular_adapter
from .adapters.cldf import CLDFWordlist
from .manifest import Lock, witness_dir

CASE_SCHEMA = "langstemma-case/0.1"
ADAPTERS = ("cldf", "asjp-lists", "tabular", "archetype")


class CaseError(ValueError):
    pass


@dataclass
class Source:
    name: str
    witness: str
    adapter: str
    path: str
    mapping: dict[str, Any] = field(default_factory=dict)
    concept_map: str | None = None  # name of a CLDF source whose ParameterTable maps concept ids to Concepticon


@dataclass
class LayerRef:
    source: str
    layer: str


@dataclass
class Collation:
    id: str
    upstream: LayerRef
    downstream: LayerRef
    scribe: dict[str, Any]
    note: str | None = None
    apparatus: bool = True  # include in the critical apparatus


@dataclass
class Case:
    id: str
    title: str
    directory: Path
    sources: dict[str, Source]
    doculects: list[dict[str, str]]
    collations: list[Collation]
    work: str | None = None
    notes: str | None = None
    concept_crosswalk: dict[str, dict[str, str]] = field(default_factory=dict)  # source -> {from: to}
    archetype: dict[str, Any] = field(default_factory=dict)  # sample of the printed source (apparatus.archetype)
    metrics: dict[str, Any] = field(default_factory=dict)  # options of `langstemma metrics`
    stemma: dict[str, Any] = field(default_factory=dict)  # options of `langstemma stemma`
    report: dict[str, Any] = field(default_factory=dict)  # options of `langstemma report`

    def collation(self, cid: str) -> Collation:
        for c in self.collations:
            if c.id == cid:
                return c
        raise KeyError(cid)

    def doculect_map(self, source: str) -> dict[str, str]:
        """Map the source's own doculect ids to the case's doculect ids."""
        src = self.sources[source]
        out = {}
        for d in self.doculects:
            own = d.get(source) or d.get(src.witness)
            if own:
                out[own] = d["id"]
        if not out and src.adapter == "archetype":
            # an archetype sample is written with the case's own doculect ids
            out = {d["id"]: d["id"] for d in self.doculects}
        return out


def _layer(d: Any, where: str) -> LayerRef:
    if not isinstance(d, dict) or "source" not in d or "layer" not in d:
        raise CaseError(f"{where}: needs 'source' and 'layer'")
    return LayerRef(str(d["source"]), str(d["layer"]))


def load_case(path: str | Path) -> Case:
    path = Path(path)
    if path.is_dir():
        path = path / "case.yaml"
    try:
        d = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise CaseError(f"cannot read case file {path}: {exc}") from exc
    if not isinstance(d, dict) or d.get("schema") != CASE_SCHEMA:
        raise CaseError(f"{path}: 'schema' must be {CASE_SCHEMA!r}")
    sources = {}
    for name, s in (d.get("sources") or {}).items():
        adapter = s.get("adapter")
        if adapter not in ADAPTERS:
            raise CaseError(f"source {name!r}: adapter must be one of {', '.join(ADAPTERS)}")
        sources[name] = Source(name=name, witness=s.get("witness", name), adapter=adapter, path=str(s["path"]),
                               mapping=s.get("mapping") or {}, concept_map=s.get("concept_map"))
    ids = set()
    for d_ in d.get("doculects") or []:
        if "id" not in d_ or d_["id"] in ids:
            raise CaseError(f"{path}: every doculect needs a unique 'id'")
        ids.add(d_["id"])
    collations = []
    for c in d.get("collations") or []:
        col = Collation(id=c["id"], upstream=_layer(c.get("upstream"), c["id"]),
                        downstream=_layer(c.get("downstream"), c["id"]), scribe=c.get("scribe") or {},
                        note=c.get("note"), apparatus=bool(c.get("apparatus", True)))
        for ref in (col.upstream, col.downstream):
            if ref.source not in sources:
                raise CaseError(f"collation {col.id!r}: unknown source {ref.source!r}")
        collations.append(col)
    crosswalk: dict[str, dict[str, str]] = {}
    for i, x in enumerate(d.get("concept_crosswalk") or []):
        if x.get("source") not in sources or not x.get("from") or not x.get("to"):
            raise CaseError(f"{path}: concept_crosswalk[{i}] needs a known 'source', 'from' and 'to'")
        crosswalk.setdefault(x["source"], {})[str(x["from"])] = str(x["to"])
    return Case(id=d["id"], title=d.get("title", d["id"]), directory=path.parent, sources=sources,
                doculects=list(d.get("doculects") or []), collations=collations, work=d.get("work"),
                notes=d.get("notes"), concept_crosswalk=crosswalk, archetype=dict(d.get("archetype") or {}),
                metrics=dict(d.get("metrics") or {}), stemma=dict(d.get("stemma") or {}),
                report=dict(d.get("report") or {}))


class SourceReader:
    """Read the records of case sources from the download cache."""

    def __init__(self, case: Case, lock: Lock, cache_dir: str | Path):
        self.case, self.lock, self.cache_dir = case, lock, Path(cache_dir)
        self._concepticon: dict[str, dict[str, str]] = {}

    def witness_root(self, source: Source) -> Path:
        entry = self.lock.witnesses.get(source.witness)
        if entry is None:
            raise CaseError(f"witness {source.witness!r} is not in the lock file; run `langstemma pin`")
        return witness_dir(self.cache_dir, entry)

    def file(self, source: Source) -> Path:
        if source.adapter == "archetype":
            return self.case.directory / source.path
        p = self.witness_root(source) / source.path
        if not p.exists():
            raise CaseError(f"{p} not found; run `langstemma fetch {source.witness}`")
        return p

    def concepticon_map(self, source_name: str) -> dict[str, str]:
        """Concept id -> Concepticon id, from a CLDF source's ParameterTable."""
        if source_name not in self._concepticon:
            src = self.case.sources[source_name]
            if src.adapter != "cldf":
                raise CaseError(f"concept_map must name a CLDF source, not {source_name!r}")
            wl = CLDFWordlist.open(self.file(src))
            cid = wl.parameters.col("concepticonReference") if wl.parameters else None
            self._concepticon[source_name] = {k: v.get(cid, "") for k, v in wl.parameters_by_id().items()} if cid else {}
        return self._concepticon[source_name]

    def records(self, source_name: str) -> Iterator[Record]:
        src = self.case.sources[source_name]
        dmap = self.case.doculect_map(source_name)
        path = self.file(src)
        if src.adapter == "cldf":
            it = CLDFWordlist.open(path).records(src.witness, doculects=dmap)
        elif src.adapter == "asjp-lists":
            it = asjp_adapter.records(path, src.witness, doculects=dmap)
        elif src.adapter == "tabular":
            it = tabular_adapter.records(path, src.witness, src.mapping)
        else:
            it = archetype_adapter.records(path)
        cmap = self.concepticon_map(src.concept_map) if src.concept_map else None
        xwalk = self.case.concept_crosswalk.get(source_name, {})
        for r in it:
            if r.doculect not in dmap:
                continue
            if cmap is not None:
                r.concepticon = cmap.get(r.concept) or None
            if r.concepticon in xwalk:
                r.extra["concepticon_in_source"] = r.concepticon
                r.concepticon = xwalk[r.concepticon]
            yield r


def check_sources(case: Case) -> list[str]:
    """Plain-language problems in a case definition (empty when fine)."""
    problems = []
    for name, src in case.sources.items():
        if not case.doculect_map(name):
            problems.append(f"source {name!r} has no doculects mapped")
        if src.concept_map and src.concept_map not in case.sources:
            problems.append(f"source {name!r}: concept_map names unknown source {src.concept_map!r}")
    return problems


__all__ = ["AdapterError", "Case", "CaseError", "Collation", "LayerRef", "Source", "SourceReader",
           "check_sources", "load_case"]
