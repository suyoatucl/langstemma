"""N2 pilot: collate two published witnesses of Liu, Wang and Bai (2007).

Witness A: lexibank/liusinitic (CLDF; BIPA segments with tone).
Witness B: ASJP Database v21 as published in lexibank/asjp (CLDF; ASJPcode
           forms plus segments re-expanded to BIPA by Lexibank).

Both witnesses cite the same printed source:
Liu Lili, Wang Hongzhong and Bai Ying (2007) 现代汉语方言核心词·特征词集.
Nanjing: Fenghuang.

The script downloads the CLDF tables, aligns entries by variety and
Concepticon ID, and reports:
  1. tone marking in each witness;
  2. concept pairs that share one ASJP form, and whether witness A
     separates them by tone only, by segments, or not at all;
  3. entries whose syllable count differs between witnesses.

Standard library only. Run: python3 n2_pilot_collation.py OUTDIR
Pin the URLs to release tags before citing any number.
Accessed: 3 November 2026 (master branch).
"""

import csv
import collections
import io
import itertools
import os
import re
import sys
import urllib.request

RAW = "https://raw.githubusercontent.com/lexibank/{repo}/master/cldf/{file}"

# ASJP doculect ID -> liusinitic variety ID.
# Selected because ASJP v21 cites Liu (2007) as the source of these lists.
PAIRS = {
    "GAN_NANCHANG": "Nanchang",
    "HAKKA_MEIZHOU_MEIXIAN": "Meixian",
    "HUI_XUANCHENG_JIXI_1": "Jixi",
    "MANDARIN_BEIJING": "Beijing",
    "MANDARIN_GUILIN_1": "Guilin",
    "MANDARIN_HARBIN_1": "Haerbin",
    "WU_SUZHOU": "Suzhou",
    "WU_WENZHOU": "Wenzhou",
    "XIANG_LOUDI_2": "Loudi",
}

TONE_CHARS = set("⁰¹²³⁴⁵⁻*")


def fetch(repo, name, cache):
    path = os.path.join(cache, f"{repo}_{name}")
    if not os.path.exists(path):
        with urllib.request.urlopen(RAW.format(repo=repo, file=name), timeout=300) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(io.StringIO(f.read())))


def strip_tone(segments):
    return " ".join(s for s in segments.split() if not set(s) <= TONE_CHARS)


def main(outdir):
    cache = os.path.join(outdir, "cache")
    os.makedirs(cache, exist_ok=True)

    a_par = {r["ID"]: r for r in fetch("asjp", "parameters.csv", cache)}
    a_lang = {r["ID"]: r for r in fetch("asjp", "languages.csv", cache)}
    l_par = {r["ID"]: r for r in fetch("liusinitic", "parameters.csv", cache)}
    l_lang = {r["ID"]: r for r in fetch("liusinitic", "languages.csv", cache)}
    gloss = {r["Concepticon_ID"]: r["Concepticon_Gloss"] for r in a_par.values()}

    A = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in fetch("asjp", "forms.csv", cache):
        if r["Language_ID"] in PAIRS:
            cid = a_par[r["Parameter_ID"]]["Concepticon_ID"]
            A[r["Language_ID"]][cid].append(r)

    L = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in fetch("liusinitic", "forms.csv", cache):
        if r["Language_ID"] in PAIRS.values():
            cid = l_par[r["Parameter_ID"]]["Concepticon_ID"]
            L[r["Language_ID"]][cid].append(r)

    rows, hom_rows = [], []
    stats = collections.Counter()
    for a_id, l_id in PAIRS.items():
        shared = sorted(c for c in A[a_id] if c and c in L[l_id])
        # 1 and 3: per-entry comparison
        for c in shared:
            af, lf = A[a_id][c][0], L[l_id][c][0]
            stats["pairs"] += 1
            stats["liu_toned"] += any(ch in "¹²³⁴⁵⁰" for ch in lf["Form"])
            mismatch = len(af["Form"].split()) != len(lf["Form"].split())
            stats["syllable_mismatch"] += mismatch
            rows.append({
                "asjp_doculect": a_id,
                "asjp_glottocode": a_lang[a_id]["Glottocode"],
                "liu_variety": l_id,
                "liu_glottocode": l_lang[l_id]["Glottocode"],
                "concepticon_id": c,
                "concept": gloss.get(c, ""),
                "asjp_form": " / ".join(x["Form"] for x in A[a_id][c]),
                "asjp_cldf_segments": " / ".join(x["Segments"] for x in A[a_id][c]),
                "liu_form": " / ".join(x["Form"] for x in L[l_id][c]),
                "liu_characters": " / ".join(x["Chinese_Characters"] for x in L[l_id][c]),
                "syllable_count_differs": mismatch,
            })
        # 2: concept pairs sharing one ASJP form
        by_form = collections.defaultdict(set)
        for c in shared:
            for x in A[a_id][c]:
                by_form[x["Form"]].add(c)
        for form, cs in by_form.items():
            for c1, c2 in itertools.combinations(sorted(cs), 2):
                t1 = {x["Segments"] for x in L[l_id][c1]}
                t2 = {x["Segments"] for x in L[l_id][c2]}
                s1 = {strip_tone(x) for x in t1}
                s2 = {strip_tone(x) for x in t2}
                if t1 & t2:
                    kind = "same in witness A"
                elif s1 & s2:
                    kind = "tone only"
                else:
                    kind = "segments"
                stats["hom_" + kind] += 1
                hom_rows.append({
                    "asjp_doculect": a_id, "asjp_form": form,
                    "concept_1": gloss.get(c1, ""),
                    "liu_1": " / ".join(x["Form"] + " " + x["Chinese_Characters"] for x in L[l_id][c1]),
                    "concept_2": gloss.get(c2, ""),
                    "liu_2": " / ".join(x["Form"] + " " + x["Chinese_Characters"] for x in L[l_id][c2]),
                    "distinguished_in_A_by": kind,
                })

    for name, data in (("n2-pilot-collation.csv", rows), ("n2-pilot-homophones.csv", hom_rows)):
        with open(os.path.join(outdir, name), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
            w.writeheader()
            w.writerows(data)
    for k, v in sorted(stats.items()):
        print(f"{k}: {v}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
