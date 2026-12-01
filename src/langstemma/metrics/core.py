"""Loss and visibility measures (README, section 1.7).

- ``lost_contrasts``: concept pairs of one doculect whose upstream readings
  differ and whose downstream readings are the same. Each pair is put in
  one class: ``tone`` (the upstream readings differ only in tone),
  ``merger`` (the scribe model writes them alike: a designed merger) or
  ``other`` (word choice, misplacement or an inconsistency). Pairs are
  also counted once per distinct pair of upstream forms, so that three
  concepts with one shared form do not count as three separate losses.
- ``merged_oppositions``: the loss profile of a rule-engine scribe, with
  the upstream frequency of each merged segment.
- ``recoverability``: the share of downstream forms that come from one
  upstream form only; for rule-engine edges also the conditional entropy
  H(upstream segment | written symbol), in bits.
- ``pseudo_precision``: segments of a re-expanded BIPA layer that differ
  from the segment of the first layer that they stand for, though they
  are valid BIPA.
- ``visibility`` and ``attribution``: from a paratext audit file that a
  coder fills in (``paratext/visibility.yaml``); descriptive, no ranking.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable

import yaml

from ..align.loci import build_loci
from ..align.segments import align
from ..case import Case, Collation, SourceReader
from ..collate.project import _norm, scribe_for
from ..scribes.engine import Scribe, builtin_preset, loss_profile
from ..sounds import SoundProvider

TONE_MARKS = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻*_˥˦˧˨˩]+")
CRITERIA = ("transcription", "unencoded", "upstream", "authors", "licence", "transformations")


def _toneless(text: str) -> str:
    return _norm(TONE_MARKS.sub("", text))


def _pairs(case: Case, collation: Collation, reader: SourceReader, provider: SoundProvider | None,
           statuses: Iterable[str]) -> dict[str, list[dict[str, Any]]]:
    """Per doculect: one entry per locus with upstream, expected and downstream readings (normalised)."""
    cs = scribe_for(case, collation, reader, provider, statuses)
    loci, _ = build_loci(case, collation, reader)
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for locus in loci:
        ups = [u.text for u in locus.upstream]
        exp = {u: cs.run(u, locus.doculect)[0] for u in ups}
        downs = [d.text for d in locus.downstream]
        matched = [(u, d) for u in ups for d in downs if _norm(exp[u]) == _norm(d)]
        out[locus.doculect].append({
            "concept": locus.concept, "gloss": locus.gloss or "", "up": {_norm(u) for u in ups},
            "up_raw": ups, "toneless": {_toneless(u) for u in ups}, "expected": {_norm(e) for e in exp.values()},
            "down": {_norm(d) for d in downs}, "down_raw": downs, "matched": matched})
    return out


def lost_contrasts(case: Case, collation: Collation, reader: SourceReader, provider: SoundProvider | None,
                   statuses: Iterable[str] = ("accepted", "candidate")) -> tuple[list[dict], list[dict]]:
    """Return the lost contrasts (one row per concept pair) and a summary per doculect."""
    rows, summary = [], []
    for doc, items in sorted(_pairs(case, collation, reader, provider, statuses).items()):
        distinct_up = lost = 0
        by_class: Counter = Counter()
        dedup: dict[str, set] = defaultdict(set)
        for a, b in combinations(items, 2):
            if a["up"] & b["up"]:
                continue  # not distinguished upstream
            distinct_up += 1
            shared = a["down"] & b["down"]
            if not shared:
                continue
            lost += 1
            if a["toneless"] & b["toneless"]:
                cls = "tone"
            elif a["expected"] & b["expected"]:
                cls = "merger"
            else:
                cls = "other"
            by_class[cls] += 1
            dedup[cls].add(frozenset([tuple(sorted(a["up"])), tuple(sorted(b["up"]))]))
            rows.append({"collation": collation.id, "doculect": doc, "concept_1": a["concept"], "gloss_1": a["gloss"],
                         "concept_2": b["concept"], "gloss_2": b["gloss"], "upstream_1": " / ".join(a["up_raw"]),
                         "upstream_2": " / ".join(b["up_raw"]), "shared_downstream": " / ".join(sorted(shared)),
                         "class": cls})
        summary.append({"collation": collation.id, "doculect": doc, "loci": len(items),
                        "pairs_distinct_upstream": distinct_up, "lost": lost,
                        **{f"lost_{c}": by_class[c] for c in ("tone", "merger", "other")},
                        **{f"distinct_{c}": len(dedup[c]) for c in ("tone", "merger", "other")}})
    return rows, summary


def merged_oppositions(case: Case, collation: Collation, reader: SourceReader,
                       provider: SoundProvider) -> list[dict]:
    """Loss profile of the preset of a rule-engine collation, per doculect."""
    scribe = Scribe.load(builtin_preset(collation.scribe["preset"]))
    loci, _ = build_loci(case, collation, reader)
    inv: dict[str, Counter] = defaultdict(Counter)
    for locus in loci:
        for u in locus.upstream:
            inv[locus.doculect].update(s for s in u.text.split() if s not in ("+", "_", "#"))
    rows = []
    for doc in sorted(inv):
        merges, dropped = loss_profile(scribe, provider, dict(inv[doc]), doc)
        for m in merges:
            rows.append({"collation": collation.id, "doculect": doc, "written": m.output,
                         "upstream": ", ".join(f"{g} x{n}" for g, n in m.inputs), "segments": len(m.inputs),
                         "weight": sum(n for _, n in m.inputs)})
        if dropped:
            rows.append({"collation": collation.id, "doculect": doc, "written": "(dropped)",
                         "upstream": ", ".join(f"{g} x{n}" for g, n in dropped), "segments": len(dropped),
                         "weight": sum(n for _, n in dropped)})
    return rows


def _entropy(counts: Iterable[int]) -> float:
    counts = [c for c in counts if c]
    total = sum(counts)
    return -sum(c / total * math.log2(c / total) for c in counts) if total else 0.0


def recoverability(case: Case, collation: Collation, reader: SourceReader, provider: SoundProvider | None,
                   statuses: Iterable[str] = ("accepted", "candidate")) -> list[dict]:
    rows = []
    engine = "preset" in collation.scribe
    scribe = None
    if engine and provider is not None:
        scribe = scribe_for(case, collation, reader, provider, statuses)
    for doc, items in sorted(_pairs(case, collation, reader, provider, statuses).items()):
        sources: dict[str, set] = defaultdict(set)
        for it in items:
            for u, d in it["matched"]:
                sources[_norm(d)].add(_norm(u))
        unique = sum(1 for v in sources.values() if len(v) == 1)
        row = {"collation": collation.id, "doculect": doc, "downstream_forms": len(sources),
               "from_one_upstream_form": unique, "share": round(unique / len(sources), 4) if sources else "",
               "h_segment_bits": "", "h_tone_bits": ""}
        if scribe is not None and scribe.projection is not None:
            joint: dict[str, Counter] = defaultdict(Counter)
            tones: Counter = Counter()
            for it in items:
                for u in it["up_raw"]:
                    for st in scribe.projection(u, doc).steps:
                        if st.how == "boundary":
                            continue
                        if st.how == "dropped":
                            tones[st.segment] += 1
                        else:
                            joint[st.output][st.segment] += 1
            total = sum(sum(c.values()) for c in joint.values())
            if total:
                row["h_segment_bits"] = round(sum(sum(c.values()) / total * _entropy(c.values())
                                                  for c in joint.values()), 4)
            if tones:
                row["h_tone_bits"] = round(_entropy(tones.values()), 4)
        rows.append(row)
    return rows


def pseudo_precision(case: Case, forward: Collation, reexpansion: Collation, reader: SourceReader,
                     provider: SoundProvider, statuses: Iterable[str] = ("accepted", "candidate")) -> tuple[list[dict], list[dict]]:
    """Compare the segments of the first layer with the re-expanded segments, at loci both edges explain."""
    fwd = _pairs(case, forward, reader, provider, statuses)
    rex = _pairs(case, reexpansion, reader, provider, statuses)

    def kind(seg: str) -> str:
        return provider(seg).kind

    def score(x: str, y: str) -> int:
        if x == y:
            return 2
        kx, ky = kind(x), kind(y)
        return 0 if kx == ky or {kx, ky} <= {"vowel", "diphthong"} else -1

    summary, subs_rows = [], []
    for doc in sorted(fwd):
        rex_by = {it["concept"]: it for it in rex.get(doc, [])}
        n_b = n_diff = 0
        subs: Counter = Counter()
        for it in fwd[doc]:
            r = rex_by.get(it["concept"])
            if not it["matched"] or r is None or not r["matched"]:
                continue
            u, form = it["matched"][0]
            b_seg = next((d for f, d in r["matched"] if _norm(f) == _norm(form)), None)
            if b_seg is None:
                continue
            a = [unicodedata.normalize("NFC", s) for s in u.split() if s not in ("+", "_", "#") and kind(s) != "tone"]
            b = [unicodedata.normalize("NFC", s) for s in b_seg.split() if s not in ("+", "_", "#")]
            for x, y in align(a, b, score):
                if y == "-":
                    continue
                n_b += 1
                if x != y:
                    n_diff += 1
                    subs[(x, y)] += 1
        summary.append({"forward": forward.id, "reexpansion": reexpansion.id, "doculect": doc,
                        "reexpanded_segments": n_b, "different_from_first_layer": n_diff,
                        "share": round(n_diff / n_b, 4) if n_b else ""})
        for (x, y), n in subs.most_common():
            subs_rows.append({"doculect": doc, "first_layer": x, "reexpanded": y, "count": n})
    return summary, subs_rows


# ----- paratext ---------------------------------------------------------------

def _plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


def author_matches(creator: str, cited: str) -> bool:
    """Whether a creator such as 'Liu Lili 刘俐李' appears in a citation ('Líu, L.' or '刘俐李').

    A citation by surname only, as in author-date style ('Hofer and Link (1980)'), counts when no
    initial follows the surname; a different initial ('Hofer, K.') does not.
    """
    han = "".join(ch for ch in creator if "一" <= ch <= "鿿")
    if han and han in cited:
        return True
    latin = [w for w in re.split(r"[\s,]+", _plain(creator)) if w and w.isascii()]
    if not latin:
        return False
    surname, initial = latin[0], (latin[1][0] if len(latin) > 1 else "")
    text = _plain(cited)
    if not initial:
        return surname in text
    if not re.search(rf"\b{re.escape(surname)}\b", text):
        return False
    if re.search(rf"\b{re.escape(surname)}\b,?\s*{re.escape(initial)}", text):
        return True
    # an author-date citation by surname only ("Hofer and Link (1980)"): no initial follows the surname
    return not re.search(rf"\b{re.escape(surname)}\b,?\s*[a-z]\.", text)


def visibility(path: str | Path, creators: list[str]) -> tuple[list[dict], list[dict]]:
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    vis, att = [], []
    for wid, w in (d.get("witnesses") or {}).items():
        row = {"witness": wid}
        for c in CRITERIA:
            e = w.get(c) or {}
            row[c] = e.get("value", "")
            row[f"{c}_note"] = e.get("note", "")
        vis.append(row)
        cited = str(w.get("cited_authors", ""))
        kept = [c for c in creators if author_matches(c, cited)]
        att.append({"witness": wid, "cited_authors": cited, "work_creators": len(creators), "kept": len(kept),
                    "fidelity": f"{len(kept)}/{len(creators)}", "kept_names": "; ".join(kept),
                    "cited_in": w.get("cited_in", "")})
    return vis, att
