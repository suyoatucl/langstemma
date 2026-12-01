"""The stemma: nodes, edges with evidence and measures, and the drawing (README, section 1.6).

A case keeps a stemma specification (``stemma/stemma.yaml``): the printed
edition and the layers of the witnesses as nodes, the edges with the
collation that measures each one and the kind of evidence (declared,
inferred, both), and the hypotheses that were weighed. ``build_stemma``
adds to each edge what the data show:

- loci compared, explained (at least one reading reproduced) and identical
  (the same set of readings), from the collation;
- designed changes by type, and remaining variants by type (from the
  apparatus); an edge with designed losses of tone, sandhi or segments
  (TD, TS, SM) is marked irreversible;
- for a collation kept out of the apparatus (``apparatus: false``), the
  designed changes from pre-coding it on the spot; its variants stay
  uncoded;
- on an edge measured through a stand-in layer (``measured_through``),
  rows that are faults of the stand-in are left out of the variants and
  counted apart (``stand_in_departures``): rows whose ``departs`` is
  ``upstream`` (the archetype check shows that the stand-in, not the
  downstream witness, departs from the source) and rows of type UL (the
  stand-in layer itself lost what the downstream keeps);
- for coded variants, which side departs from the source where the locus
  was checked (``departs``);
- lost contrasts, recoverability and pseudo-precision (from the measures
  in ``metrics/``, when present).

Two aids for inference come with it: an agreement matrix of the layers at
loci where the reading classes differ (``agreement.csv``), and the origin
of the variants of a downstream witness that has an earlier version
(``variant-origins.csv``). Designed changes never count as agreement in
error: the reading classes already join layers whose differences the
scribe models explain (the polygenesis filter).

An edge with ``kind: comparison`` records a comparison that is not a step
of copying, for example a stand-in layer compared with a later version of a
witness: it is measured like any other edge, drawn as a grey dashed line
without an arrowhead, and kept out of the layout of the descent.

The drawing follows the OpenStemmata conventions where they apply:
hypothetical nodes grey, uncertain edges grey. Evidence is shown by line
style (solid: declared and inferred; dashed: declared only; dotted:
inferred only) and irreversible steps by a thicker line.
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
from collections import Counter, defaultdict
from html import escape
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable

import yaml

from ..apparatus.alignment import alignment_table
from ..apparatus.schema import is_variant
from ..case import Case, SourceReader
from ..collate.project import compare, needs_provider, summarise
from ..sounds import SoundProvider

IRREVERSIBLE = ("TD", "TS", "SM")
INK, INK_2, MUTED, SURFACE = "#0b0b0b", "#52514e", "#9a9893", "#fcfcfb"
SERIES = {1: "#2a78d6", 2: "#eb6834", 3: "#1baf7a"}  # validated categorical slots (light surface)
STYLE = {"both": "solid", "declared": "dashed", "inferred": "dotted"}


class StemmaError(ValueError):
    pass


def load_spec(path: str | Path) -> dict[str, Any]:
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    ids = {n["id"] for n in d.get("nodes") or []}
    for e in d.get("edges") or []:
        if e["from"] not in ids or e["to"] not in ids:
            raise StemmaError(f"edge {e['from']} -> {e['to']}: unknown node")
        if e.get("evidence", "both") not in STYLE:
            raise StemmaError(f"edge {e['from']} -> {e['to']}: evidence must be one of {', '.join(STYLE)}")
        if e.get("kind", "descent") not in ("descent", "comparison"):
            raise StemmaError(f"edge {e['from']} -> {e['to']}: kind must be descent or comparison")
    return d


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def stand_in_fault(row: dict[str, str]) -> bool:
    """A variant row that a stand-in upstream layer causes: it departs from the source, or it lost what the
    downstream keeps (type UL)."""
    return is_variant(row) and (row.get("departs") == "upstream" or row.get("type") == "UL")


def edge_measures(case: Case, reader: SourceReader, provider: SoundProvider | None, edge: dict[str, Any],
                  apparatus: list[dict[str, str]], metrics_dir: Path,
                  statuses: Iterable[str]) -> dict[str, Any]:
    cid = edge.get("collation")
    out: dict[str, Any] = {}
    if not cid:
        return out
    col = case.collation(cid)
    rows = [r for r in apparatus if r["collation"] == cid]
    if not (needs_provider(col.scribe) and provider is None):
        comps, _, label = compare(case, col, reader, provider, tuple(statuses))
        s = summarise(comps)
        out.update(scribe=label, loci=s.loci, explained=s.explained, identical=s.identical)
        if not col.apparatus and not rows:
            # a collation kept out of the apparatus (counts only): pre-code it here, so that the edge still
            # shows its designed changes; its variants stay uncoded
            from ..apparatus.build import rows_from_precoded
            from ..collate.precode import precode

            rows = rows_from_precoded(case.id, cid, label, precode(case, col, reader, provider, tuple(statuses)))
    if edge.get("measured_through"):
        # the stand-in layer, not the downstream witness, is responsible for these rows
        stand_in = [r for r in rows if stand_in_fault(r)]
        rows = [r for r in rows if not stand_in_fault(r)]
        if stand_in:
            out["stand_in_departures"] = dict(Counter(r["type"] or "uncoded" for r in stand_in).most_common())
    automatic_designed = [r for r in rows if r["precode"] == "designed" and not is_variant(r)]
    designed = Counter(r["type"] for r in automatic_designed)
    variants = Counter(r["type"] or "uncoded" for r in rows if is_variant(r))
    out["designed"] = dict(designed.most_common())
    out["variants"] = dict(variants.most_common())
    departs = Counter(r.get("departs") or "not checked" for r in rows if is_variant(r))
    if set(departs) - {"not checked"}:
        out["departs"] = dict(departs.most_common())
    # a row has one type, but its flags record every designed loss (TD with SM:... flags)
    flagged = Counter()
    for r in automatic_designed:
        flagged.update({f.split(":")[0] for f in r["flags"].split("; ") if f.split(":")[0] in IRREVERSIBLE})
    out["irreversible"] = {t: max(designed.get(t, 0), flagged.get(t, 0)) for t in IRREVERSIBLE
                           if designed.get(t) or flagged.get(t)}
    lost = [r for r in _read_csv(metrics_dir / "lost-contrasts-summary.csv") if r["collation"] == cid]
    if lost:
        out["lost_contrasts"] = {k: sum(int(r[f"lost_{k}"]) for r in lost) for k in ("tone", "merger", "other")}
    rec = [r for r in _read_csv(metrics_dir / "recoverability.csv") if r["collation"] == cid and r["share"]]
    if rec:
        n = sum(int(r["downstream_forms"]) for r in rec)
        out["recoverability"] = round(sum(int(r["from_one_upstream_form"]) for r in rec) / n, 4) if n else None
    pp = [r for r in _read_csv(metrics_dir / "pseudo-precision.csv") if r.get("reexpansion") == cid]
    if pp:
        n = sum(int(r["reexpanded_segments"]) for r in pp)
        out["pseudo_precision"] = round(sum(int(r["different_from_first_layer"]) for r in pp) / n, 4) if n else None
    return out


def agreement(nodes: list[str], rows) -> list[dict[str, Any]]:
    """Pairs of layers at loci where the reading classes differ: shared and different classes."""
    out = []
    for a, b in combinations(nodes, 2):
        both = same = 0
        for r in rows:
            if a not in r.classes or b not in r.classes or len(set(r.classes.values())) < 2:
                continue
            both += 1
            same += r.classes[a] == r.classes[b]
        out.append({"layer_1": a, "layer_2": b, "informative_loci": both, "same_class": same,
                    "different_class": both - same})
    return out


def variant_origins(case: Case, reader: SourceReader, provider: SoundProvider | None,
                    apparatus: list[dict[str, str]], variants_collation: str,
                    earlier_collation: str) -> list[dict[str, str]]:
    """For each variant on ``variants_collation``, whether the downstream reading was already in the earlier version.

    Rows that the upstream layer causes (``departs: upstream``, or type UL)
    are not variants of the downstream witness and are left out.
    """
    col = case.collation(earlier_collation)
    comps, _, _ = compare(case, col, reader, provider)
    earlier = {(c.locus.doculect, c.locus.concept): [u.text for u in c.locus.upstream] for c in comps}
    from ..collate.project import _norm

    out = []
    for r in apparatus:
        if r["collation"] != variants_collation or not is_variant(r) or stand_in_fault(r):
            continue
        old = earlier.get((r["doculect"], r["concept"]))
        now = {_norm(x) for x in r["downstream"].split(" / ")}
        if old is None:
            origin = "not in the earlier version"
        elif now & {_norm(x) for x in old}:
            origin = "already in the earlier version"
        else:
            origin = "changed after the earlier version"
        out.append({"id": r["id"], "doculect": r["doculect"], "concept": r["concept"], "gloss": r["gloss"],
                    "type": r["type"], "departs": r.get("departs", ""), "upstream": r["upstream"],
                    "downstream": r["downstream"], "earlier": " / ".join(old or []), "origin": origin})
    return out


def build_stemma(case: Case, reader: SourceReader, provider: SoundProvider | None, apparatus: list[dict[str, str]],
                 statuses: Iterable[str] = ("accepted", "candidate")) -> tuple[dict[str, Any], dict[str, list]]:
    cfg = case.stemma or {}
    spec = load_spec(case.directory / cfg["spec"])
    metrics_dir = case.directory / "metrics"
    statuses = tuple(statuses)
    for e in spec.get("edges") or []:
        e["measures"] = edge_measures(case, reader, provider, e, apparatus, metrics_dir, statuses)
    nodes, rows, skipped = alignment_table(case, reader, provider, statuses)
    tables: dict[str, list] = {"agreement.csv": agreement([n for n in nodes if n in {x["id"] for x in spec["nodes"]}],
                                                         rows)}
    origins_cfg = cfg.get("origins")
    if origins_cfg:
        o = variant_origins(case, reader, provider, apparatus, origins_cfg["variants"], origins_cfg["earlier"])
        tables["variant-origins.csv"] = o
        spec["variant_origins"] = dict(Counter(r["origin"] for r in o))
    spec["skipped_collations"] = skipped
    return spec, tables


# ----- drawing -------------------------------------------------------------------

def _fmt(n: int) -> str:
    return f"{n:,}"


def _edge_label(e: dict[str, Any]) -> str:
    m = e.get("measures") or {}
    lines = [escape(x) for x in e.get("transformation", "").split(" | ")]
    if m.get("loci"):
        lines.append(f"explained {_fmt(m['explained'])} of {_fmt(m['loci'])}")
    if m.get("irreversible"):
        names = {"TD": "tone", "TS": "sandhi", "SM": "merged segments"}
        lines += ["irreversible:", ", ".join(names[t] for t in m["irreversible"])]
    if m.get("pseudo_precision"):
        lines.append(f"pseudo-precision {m['pseudo_precision']:.0%}")
    return "<" + "<br/>".join(lines) + ">"


def to_dot(spec: dict[str, Any]) -> str:
    groups = {g["id"]: g for g in spec.get("groups") or []}
    q = lambda s: '"' + s.replace('"', '\\"') + '"'  # noqa: E731
    out = ["digraph stemma {",
           f'  graph [rankdir=TB, bgcolor="{SURFACE}", fontname="DejaVu Sans", fontsize=12, fontcolor="{INK}", '
           f'nodesep=0.45, ranksep=0.55, pad=0.25, labelloc=t, label=<<b>{escape(spec.get("title", ""))}</b>>];',
           f'  node [shape=box, style="rounded,filled", fillcolor="#ffffff", color="{INK_2}", penwidth=1.4, '
           f'fontname="DejaVu Sans", fontsize=11, fontcolor="{INK}", margin="0.12,0.06"];',
           f'  edge [color="{INK_2}", fontname="DejaVu Sans", fontsize=9, fontcolor="{INK_2}", arrowsize=0.7, '
           f'penwidth=1.3];']

    def node_line(n: dict[str, Any]) -> str:
        label = f"<b>{escape(n['label'])}</b>"
        if n.get("detail"):
            label += f'<br/><font point-size="9" color="{INK_2}">{escape(n["detail"])}</font>'
        attrs = [f"label=<{label}>", f"tooltip={q(n.get('detail', n['label']))}"]
        if n.get("kind") == "edition":
            attrs += ["peripheries=2", 'style="filled"']
        if n.get("kind") == "hypothetical":
            attrs += [f'color="{MUTED}"', f'fontcolor="{MUTED}"', 'style="rounded,dashed"']
        elif n.get("group") in groups:
            attrs.append(f'color="{SERIES.get(groups[n["group"]].get("colour", 1), INK_2)}"')
        return f"    {q(n['id'])} [{', '.join(attrs)}];"

    members: dict[str, list] = defaultdict(list)
    for n in spec["nodes"]:
        members[n.get("group")].append(n)
    for n in members.pop(None, []):
        out.append(node_line(n))
    for gid, ns in members.items():
        g = groups.get(gid, {"label": gid})
        colour = SERIES.get(g.get("colour", 1), INK_2)
        out.append(f"  subgraph {q('cluster_' + gid)} {{")
        text = "".join(f'{escape(x)}<br align="left"/>' for x in g["label"].split(" | "))
        out.append(f'    label=<{text}>; fontsize=10; fontcolor="{INK}"; style="rounded"; color="{colour}"; '
                   f'penwidth=1.6; labeljust=l; labelloc=b; margin=14;')
        out += [node_line(n) for n in ns]
        out.append("  }")
    for e in spec.get("edges") or []:
        m = e.get("measures") or {}
        if e.get("kind") == "comparison":
            attrs = ["style=dashed", f'color="{MUTED}"', f'fontcolor="{MUTED}"', "arrowhead=none",
                     "constraint=false", f"label={_edge_label(e)}"]
            out.append(f"  {q(e['from'])} -> {q(e['to'])} [{', '.join(attrs)}];")
            continue
        attrs = [f"style={STYLE[e.get('evidence', 'both')]}", f"label={_edge_label(e)}",
                 f"tooltip={q('; '.join(x for x in (e.get('agent', ''), e.get('declared', ''), e.get('note', '')) if x))}"]
        if m.get("irreversible"):
            attrs.append("penwidth=2.6")
        if e.get("uncertain"):
            attrs.append(f'color="{MUTED}"')
        out.append(f"  {q(e['from'])} -> {q(e['to'])} [{', '.join(attrs)}];")
    out += ['  subgraph cluster_key {', f'    label=<Key>; fontsize=9; fontcolor="{INK_2}"; style="rounded"; '
            f'color="#dcdbd5"; margin=10;',
            '    node [shape=point, width=0.04, color="#52514e"];']
    key = (("solid", "1.3", "declared and inferred", ""), ("dashed", "1.3", "declared only", ""),
           ("dotted", "1.3", "inferred only", ""), ("solid", "2.6", "information lost", ""))
    if any(e.get("kind") == "comparison" for e in spec.get("edges") or []):
        key += (("dashed", "1.3", "compared, not copied", f', color="{MUTED}", arrowhead=none'),)
    for i, (style, width, text, extra) in enumerate(key):
        out.append(f"    {{rank=same; k{i}a; k{i}b;}}")
        out.append(f'    k{i}a -> k{i}b [style={style}, penwidth={width}, label=<{text}>, minlen=3{extra}];')
        if i:
            out.append(f"    k{i - 1}a -> k{i}a [style=invis];")
    out.append("  }")
    out.append("}")
    return "\n".join(out) + "\n"


def render(dot_path: Path, formats: Iterable[str] = ("svg", "png")) -> list[Path]:
    """Render with Graphviz when it is installed; return the files written."""
    exe = shutil.which("dot")
    if exe is None:
        return []
    written = []
    for fmt in formats:
        out = dot_path.with_suffix(f".{fmt}")
        cmd = [exe, f"-T{fmt}", str(dot_path), "-o", str(out)] + (["-Gdpi=300"] if fmt == "png" else [])
        subprocess.run(cmd, check=True, capture_output=True)
        written.append(out)
    return written


def write_stemma(spec: dict[str, Any], tables: dict[str, list], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    p = out_dir / "stemma.json"
    p.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    paths.append(p)
    for name, rows in tables.items():
        p = out_dir / name
        cols: list[str] = []
        for r in rows:
            cols += [k for k in r if k not in cols]
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols or ["empty"], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        paths.append(p)
    dot = out_dir / "stemma.dot"
    dot.write_text(to_dot(spec), encoding="utf-8")
    paths.append(dot)
    return paths + render(dot)
