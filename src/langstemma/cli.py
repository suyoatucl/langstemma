"""Command line interface: ``langstemma <command>``.

Commands available in this version:

- ``witnesses``: list the works, witnesses and references in the manifest;
- ``pin``: resolve revisions, download files and write the lock file;
- ``fetch``: download the locked files into the cache and check them;
- ``verify``: check the cache against the lock without using the network;
- ``check``: run the collations of a case and report how much each scribe
  model explains;
- ``apparatus``: pre-code every locus and write ``apparatus/apparatus.csv``;
- ``explain``: show, segment by segment, how one locus was projected;
- ``review export`` and ``review import``: the review workbook.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .manifest import ManifestError, fetch, load_lock, load_manifest, pin, verify, write_lock

DEFAULT_MANIFEST = Path("witnesses/manifest.yaml")
DEFAULT_LOCK = Path("witnesses/manifest.lock.yaml")
DEFAULT_CACHE = Path("cache")


def _cmd_witnesses(args: argparse.Namespace) -> int:
    m = load_manifest(args.manifest)
    lock = load_lock(args.lock)
    print(f"Works ({len(m.works)}):")
    for w in m.works:
        eds = ", ".join(f"{e.id} [{e.access}]" for e in w.editions)
        print(f"  {w.id:20s} {w.title[:60]}  editions: {eds}")
    print(f"Witnesses ({len(m.witnesses)}):")
    for w in m.witnesses:
        locked = lock.witnesses.get(w.id)
        rev = locked.revision[:12] if locked and locked.revision else ("locked" if locked else "not pinned")
        where = w.source.repo or w.source.base
        print(f"  {w.id:20s} {w.format:6s} {where} @ {w.source.ref or '-'} ({rev}); "
              f"{len(w.files)} files; licence {w.licence or 'unknown'}")
    print(f"References ({len(m.references)}):")
    for r in m.references:
        locked = lock.references.get(r.id)
        rev = locked.revision[:12] if locked and locked.revision else "not pinned"
        print(f"  {r.id:20s} {r.source.repo} @ {r.source.ref} ({rev})")
    return 0


def _cmd_pin(args: argparse.Namespace) -> int:
    m = load_manifest(args.manifest)
    lock = load_lock(args.lock)
    pin(m, lock, args.cache, ids=args.ids or None, report=print)
    write_lock(lock, args.lock)
    print(f"wrote {args.lock}")
    return 0


def _cmd_fetch(args: argparse.Namespace) -> int:
    lock = load_lock(args.lock)
    if not lock.witnesses and not lock.references:
        print(f"{args.lock} is empty or missing; run `langstemma pin` first", file=sys.stderr)
        return 1
    fetch(lock, args.cache, ids=args.ids or None, references=not args.no_references, report=print)
    problems = verify(lock, args.cache, ids=args.ids or None)
    for p in problems:
        print(f"{p.id}: {p.path}: {p.issue}", file=sys.stderr)
    print("all files present and verified" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


def _cmd_verify(args: argparse.Namespace) -> int:
    lock = load_lock(args.lock)
    problems = verify(lock, args.cache, ids=args.ids or None)
    for p in problems:
        print(f"{p.id}: {p.path}: {p.issue}")
    print("all files present and verified" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


def _cmd_check(args: argparse.Namespace) -> int:
    from .case import SourceReader, load_case
    from .collate.project import compare, needs_provider, scribe_kind, summarise
    from .sounds import CLTSProvider, find_clts

    case = load_case(args.case)
    lock = load_lock(args.lock)
    reader = SourceReader(case, lock, args.cache)
    try:
        provider = CLTSProvider(find_clts(args.cache, lock))
    except FileNotFoundError as exc:
        provider = None
        print(f"note: {exc}; preset scribes will be skipped", file=sys.stderr)
    statuses = ("accepted",) if args.accepted_only else ("accepted", "candidate")
    if args.no_conventions:
        statuses = ()  # the published table alone
    for col in case.collations:
        if args.collation and col.id not in args.collation:
            continue
        if needs_provider(col.scribe) and provider is None:
            print(f"{col.id}: skipped (no CLTS data)")
            continue
        engine = scribe_kind(col.scribe) == "engine"
        comps, skipped, label = compare(case, col, reader, provider, statuses)
        s = summarise(comps)
        print(f"\n{col.id} [{label}]: {s.explained}/{s.loci} loci explained ({s.rate:.1%}): at least one "
              f"reading reproduced; the same set of readings at {s.identical}/{s.loci}")
        for doc, (ok, n) in s.by_doculect.items():
            print(f"  {doc:10s} {ok:4d}/{n:<4d} ({ok / n:.0%})")
        if s.unknown:
            print("  unknown segments: " + ", ".join(f"{k} x{v}" for k, v in s.unknown.most_common(10)))
        if args.details:
            for doc, counts in sorted(s.residual_correspondences.items()):
                top = ", ".join(f"{a}>{b} x{n}" for (a, b), n in counts.most_common(args.details))
                print(f"  residue {doc}: {top}")
            for c in s.low_similarity[: args.details]:
                print(f"  low similarity {c.locus.doculect} {c.locus.gloss}: expected {c.best_expected!r}, "
                      f"actual {c.best_actual!r}")
        if args.losses and engine:
            from .scribes.engine import Scribe, builtin_preset, loss_profile

            base = Scribe.load(builtin_preset(col.scribe["preset"]))
            inv: dict[str, dict[str, int]] = {}
            for c in comps:
                d = inv.setdefault(c.locus.doculect, {})
                for u in c.locus.upstream:
                    for s in u.text.split():
                        if s not in ("+", "_"):
                            d[s] = d.get(s, 0) + 1
            for doc in sorted(inv):
                merges, dropped = loss_profile(base, provider, inv[doc], doc)
                text = "; ".join(f"{m.output} <- " + ", ".join(f"{g} x{n}" for g, n in m.inputs)
                                 for m in merges[: args.losses])
                print(f"  losses {doc}: {sum(n for _, n in dropped)} tones dropped; merges: {text}")
        if args.induce and engine:
            from .collate.project import scribe_for
            from .scribes.induce import induce

            cs = scribe_for(case, col, reader, provider, statuses)
            for cand in induce(comps, cs.projection, min_count=args.induce):
                print(f"  candidate {cand.doculect:10s} [{cand.segment}] written {cand.expected!r} -> "
                      f"found {cand.actual!r} x{cand.count}  e.g. {', '.join(cand.examples)}")
        for k, v in skipped.items():
            if v:
                print(f"  ({k}: {v})")
    return 0


def _setup(args: argparse.Namespace):
    from .case import SourceReader, load_case
    from .sounds import CLTSProvider, find_clts

    case = load_case(args.case)
    lock = load_lock(args.lock)
    reader = SourceReader(case, lock, args.cache)
    try:
        provider = CLTSProvider(find_clts(args.cache, lock))
    except FileNotFoundError as exc:
        provider = None
        print(f"note: {exc}; preset scribes will be skipped", file=sys.stderr)
    return case, reader, provider


def _cmd_apparatus(args: argparse.Namespace) -> int:
    from collections import Counter

    from .apparatus.build import (apply_review_log, load_first_pass, merge_first_pass, read_review_log,
                                  rows_from_precoded, write_csv)
    from .collate.precode import precode
    from .collate.project import scribe_for

    case, reader, provider = _setup(args)
    statuses = ("accepted",) if args.accepted_only else ("accepted", "candidate")
    rows = []
    for col in case.collations:
        if not col.apparatus or (args.collation and col.id not in args.collation):
            continue
        label = scribe_for(case, col, reader, provider, statuses).label
        items = precode(case, col, reader, provider, statuses)
        rows += rows_from_precoded(case.id, col.id, label, items)
    out_dir = case.directory / "apparatus"
    unused = merge_first_pass(rows, load_first_pass(out_dir / "first-pass.yaml"))
    unused += merge_first_pass(rows, load_first_pass(out_dir / "second-pass.yaml"), status="revised",
                               keep_prior=True)
    if case.archetype.get("sample"):
        from .apparatus.archetype import fill_rows, page_index, read_sample_csv

        filled = fill_rows(rows, read_sample_csv(case.directory / case.archetype["sample"]),
                           page_index(case, reader))
        if filled:
            print(f"  readings of the printed source filled into {filled} rows")
    revised = [r for r in rows if r["status"] == "revised"]
    if revised:
        print(f"  revised in the second pass: {len(revised)} rows, "
              f"{sum(r['prior_type'] != r['type'] for r in revised)} with another type")
    departs = Counter(r["departs"] for r in rows if r["departs"])
    if departs:
        print("  departs from the printed source: " + ", ".join(f"{k} {v}" for k, v in sorted(departs.items())))
    missing = apply_review_log(rows, read_review_log(out_dir / "review-log.csv"))
    write_csv(rows, out_dir / "apparatus.csv")
    print(f"wrote {out_dir / 'apparatus.csv'}: {len(rows)} rows")
    for (col, pre), n in sorted(Counter((r["collation"], r["precode"]) for r in rows).items()):
        print(f"  {col:22s} {pre:18s} {n:4d}")
    print("  status: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(r["status"] for r in rows).items())))
    for rid in unused:
        print(f"  warning: first-pass entry matches no row: {rid}", file=sys.stderr)
    for rid in missing:
        print(f"  warning: review-log entry matches no row: {rid}", file=sys.stderr)
    return 0


def _cmd_alignment(args: argparse.Namespace) -> int:
    from .apparatus.alignment import alignment_table, write_alignment

    case, reader, provider = _setup(args)
    statuses = ("accepted",) if args.accepted_only else ("accepted", "candidate")
    nodes, rows, skipped = alignment_table(case, reader, provider, statuses)
    paths = write_alignment(case.id, nodes, rows, case.directory / "apparatus")
    print(f"{len(rows)} loci x {len(nodes)} layers: " + ", ".join(str(p) for p in paths))
    for cid in skipped:
        print(f"  note: collation {cid} skipped (no CLTS data); its layers are not joined", file=sys.stderr)
    return 0


def _cmd_census(args: argparse.Namespace) -> int:
    from .census.core import RELATIONS, load_census, run_census, totals, write_census

    census = load_census(args.census)
    rows, per_group = run_census(census, load_lock(args.lock), args.cache)
    paths = write_census(rows, per_group, census.directory)
    print(f"{census.title}")
    print(f"  {'group':14s} {'rel':4s} {'matched':>7s} {'excl':>5s} {'lists':>6s} {'comb':>5s} "
          f"{'in other witness':>17s} {'pointers':>9s} {'disagree':>9s}")
    for s in per_group:
        share = f"{s['in_witness']}/{s['with_glottocode']}" if s["witness"] else "-"
        print(f"  {s['group']:14s} {s['relation']:4s} {s['matched']:7d} {s['excluded']:5d} {s['lists']:6d} "
              f"{s['combined']:5d} {share:>17s} {s['pointers']:9d} {s['pointer_disagrees']:9d}")
    for rel, n in sorted(totals(per_group).items()):
        print(f"  {rel}: {n} lists ({RELATIONS[rel]})")
    print("wrote " + ", ".join(str(p) for p in paths))
    return 0


def _cmd_archetype(args: argparse.Namespace) -> int:
    import datetime as _dt

    from .apparatus import archetype as arch
    from .apparatus.build import read_csv

    case, reader, _ = _setup(args)
    cfg = case.archetype
    if not cfg.get("sample"):
        print("the case file has no 'archetype' block with a 'sample' path", file=sys.stderr)
        return 2
    csv_path = case.directory / cfg["sample"]
    shown = list(cfg.get("show") or [])
    if args.action == "export":
        rows = read_csv(case.directory / "apparatus" / "apparatus.csv")
        existing = arch.read_sample_csv(csv_path)
        # controls are drawn in the first round only; later rounds add required loci
        sample = arch.build_sample(case, rows, arch.page_index(case, reader), draw_controls=not existing)
        sample = arch.keep_entered(sample, existing)
        arch.write_sample_csv(sample, csv_path, cfg.get("edition", ""))
        out = args.file or (csv_path.with_suffix(".xlsx") if args.lang == "zh"
                            else csv_path.with_name(csv_path.stem + "-en.xlsx"))
        counts = arch.export_sample(sample, out, shown, args.lang)
        print(f"wrote {out} and {csv_path}: {counts['required']} required and {counts['control']} control loci "
              f"on {counts['pages']} pages")
        return 0
    if not args.file or not args.reviewer:
        print("archetype import needs the workbook file and --reviewer", file=sys.stderr)
        return 2
    sample = arch.sample_from_csv(csv_path)
    sample, filled = arch.import_sample(args.file, sample, args.reviewer, _dt.date.today().isoformat(),
                                        shown[0] if shown else None)
    arch.write_sample_csv(sample, csv_path, cfg.get("edition", ""))
    print(f"wrote {csv_path}: {filled} loci with readings of the printed source")
    print("run `langstemma apparatus` to copy them into the apparatus")
    return 0


def _write_rows(rows: list[dict], path: Path) -> None:
    import csv as _csv

    path.parent.mkdir(parents=True, exist_ok=True)
    cols: list[str] = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = _csv.DictWriter(f, fieldnames=cols or ["empty"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _cmd_metrics(args: argparse.Namespace) -> int:
    from .collate.project import needs_provider, scribe_kind
    from .manifest import load_manifest
    from .metrics import core as m

    case, reader, provider = _setup(args)
    statuses = ("accepted",) if args.accepted_only else ("accepted", "candidate")
    out = case.directory / "metrics"
    contrasts, contrast_summary, merges, recov = [], [], [], []
    for col in case.collations:
        if case.sources[col.upstream.source].adapter == "archetype" or col.upstream == col.downstream:
            continue
        if needs_provider(col.scribe) and provider is None:
            print(f"  {col.id}: skipped (no CLTS data)", file=sys.stderr)
            continue
        rows, summary = m.lost_contrasts(case, col, reader, provider, statuses)
        contrasts += rows
        contrast_summary += summary
        recov += m.recoverability(case, col, reader, provider, statuses)
        if scribe_kind(col.scribe) == "engine":
            merges += m.merged_oppositions(case, col, reader, provider)
    files = {"lost-contrasts.csv": contrasts, "lost-contrasts-summary.csv": contrast_summary,
             "merged-oppositions.csv": merges, "recoverability.csv": recov}
    pp = case.metrics.get("pseudo_precision")
    if pp and provider is not None:
        summary, subs = m.pseudo_precision(case, case.collation(pp["forward"]), case.collation(pp["reexpansion"]),
                                           reader, provider, statuses)
        files["pseudo-precision.csv"], files["pseudo-precision-segments.csv"] = summary, subs
    if case.metrics.get("visibility"):
        work = load_manifest(args.manifest).work(case.work) if case.work else None
        vis, att = m.visibility(case.directory / case.metrics["visibility"], list(work.creators) if work else [])
        files["visibility.csv"], files["attribution.csv"] = vis, att
    for name, rows in files.items():
        _write_rows(rows, out / name)
    by_col: dict[str, list] = {}
    for s in contrast_summary:
        by_col.setdefault(s["collation"], []).append(s)
    for cid, ss in by_col.items():
        tot = {k: sum(s[k] for s in ss) for k in ("lost", "lost_tone", "lost_merger", "lost_other",
                                                    "distinct_tone", "distinct_merger", "distinct_other")}
        print(f"{cid}: {tot['lost']} lost contrasts (tone {tot['lost_tone']}, merger {tot['lost_merger']}, "
              f"other {tot['lost_other']}; distinct form pairs {tot['distinct_tone']}, {tot['distinct_merger']}, "
              f"{tot['distinct_other']})")
    print(f"wrote {len(files)} files to {out}")
    return 0


def _cmd_stemma(args: argparse.Namespace) -> int:
    from .apparatus.build import read_csv
    from .stemma import build_stemma, write_stemma

    case, reader, provider = _setup(args)
    if not case.stemma.get("spec"):
        print("the case file has no 'stemma' block with a 'spec' path", file=sys.stderr)
        return 2
    statuses = ("accepted",) if args.accepted_only else ("accepted", "candidate")
    apparatus = read_csv(case.directory / "apparatus" / "apparatus.csv")
    spec, tables = build_stemma(case, reader, provider, apparatus, statuses)
    paths = write_stemma(spec, tables, (case.directory / case.stemma["spec"]).parent)
    for e in spec["edges"]:
        m = e.get("measures") or {}
        print(f"  {e['from']} -> {e['to']} [{e.get('evidence', 'both')}]: "
              + (f"{m['explained']}/{m['loci']} explained" if m.get("loci") else "no loci yet")
              + (f"; irreversible {m['irreversible']}" if m.get("irreversible") else ""))
    if spec.get("variant_origins"):
        print("  variants of the later version: " + ", ".join(f"{k} {v}" for k, v in spec["variant_origins"].items()))
    if not any(p.suffix == ".svg" for p in paths):
        print("  note: Graphviz (dot) is not installed; wrote stemma.dot only", file=sys.stderr)
    print("wrote " + ", ".join(str(p) for p in paths))
    return 0


def _cmd_explain(args: argparse.Namespace) -> int:
    from .align.loci import build_loci
    from .align.segments import align, asjp_symbols
    from .collate.project import _norm, scribe_for

    case, reader, provider = _setup(args)
    col = case.collation(args.collation)
    cs = scribe_for(case, col, reader, provider, ("accepted",) if args.accepted_only else ("accepted", "candidate"))
    loci, _ = build_loci(case, col, reader)
    found = [l for l in loci if l.doculect == args.doculect and
             (l.concept == args.concept or (args.gloss and (l.gloss or "").strip("*").lower() == args.gloss.lower()))]
    if not found:
        print("no such locus", file=sys.stderr)
        return 1
    for locus in found:
        print(f"{case.id} / {col.id} / {locus.doculect} / {locus.gloss} (Concepticon {locus.concept})")
        print(f"  scribe: {cs.label}")
        actual = [d.text for d in locus.downstream]
        print(f"  downstream: {' / '.join(actual)}")
        for u in locus.upstream:
            print(f"  upstream: {u.text}")
            if cs.projection is not None:
                p = cs.projection(u.text, locus.doculect)
                for s in p.steps:
                    print(f"    {s.segment:8s} -> {s.output!r:8s} {s.how}")
                if p.rewrites:
                    print(f"    rewrites: {'; '.join(p.rewrites)}")
                text = p.text
            else:
                tr = cs.traced(u.text, locus.doculect)
                if tr.rules:
                    print(f"    rules: {', '.join(tr.rules)}" + (f" ({', '.join(tr.flags)})" if tr.flags else ""))
                if tr.unknown:
                    print(f"    unknown: {', '.join(tr.unknown)}")
                text = tr.text
            ok = _norm(text) in {_norm(a) for a in actual}
            print(f"  expected: {text}   {'= downstream' if ok else '!= downstream'}")
            if not ok and actual:
                best = max(actual, key=lambda a: len(set(asjp_symbols(a)) & set(asjp_symbols(text))))
                pairs = align(asjp_symbols(text), asjp_symbols(best))
                print("  alignment: " + "  ".join(f"{x}:{y}" for x, y in pairs))
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    import csv as _csv
    import datetime as _dt

    from .apparatus.build import REVIEW_LOG_COLUMNS, read_csv
    from .apparatus.workbook import export_workbook, import_workbook, set_convention_status, translate_workbook
    from .case import load_case

    case = load_case(args.case)
    app_dir = case.directory / "apparatus"
    if args.action == "translate":
        if not args.file or not args.output:
            print("review translate needs the workbook and the output path", file=sys.stderr)
            return 2
        if args.output.exists() and not args.force:
            print(f"{args.output} exists; pass --force to replace it", file=sys.stderr)
            return 2
        renamed = translate_workbook(args.file, args.output)
        print(f"wrote {args.output}: {len(renamed)} sheets in English; the reviewer's entries are unchanged")
        return 0
    rows = read_csv(app_dir / "apparatus.csv")
    conv_files = sorted({case.directory / c for col in case.collations
                         for c in (col.scribe.get("conventions") or [])})
    if args.action == "export":
        out = args.file or app_dir / ("review-workbook.xlsx" if args.lang == "zh" else "review-workbook-en.xlsx")
        if out.exists() and not args.force:
            # a filled workbook is the record of a review; never overwrite it by accident
            print(f"{out} exists; pass another path, or --force to replace it", file=sys.stderr)
            return 2
        counts = export_workbook(rows, out, conv_files, tuple(args.sample_collation or ()), args.lang)
        print(f"wrote {out}: {counts['review']} rows to review, {counts['sample']} sampled, "
              f"{counts['conventions']} conventions")
        return 0
    if not args.file or not args.reviewer:
        print("review import needs the workbook file and --reviewer", file=sys.stderr)
        return 2
    date = _dt.date.today().isoformat()
    log, conv = import_workbook(args.file, rows, args.reviewer, date)
    log_path = app_dir / "review-log.csv"
    new_file = not log_path.exists()
    with open(log_path, "a", encoding="utf-8", newline="") as f:
        w = _csv.DictWriter(f, fieldnames=REVIEW_LOG_COLUMNS, lineterminator="\n")
        if new_file:
            w.writeheader()
        w.writerows(log)
    by_name = {p.name: p for p in conv_files}
    changed = sum(set_convention_status(by_name[fname], section, index, status, args.reviewer, date, note)
                  for fname, section, index, status, note in conv)
    print(f"logged {len(log)} change(s) to {log_path}; {changed} convention status change(s)")
    print("run `langstemma apparatus` to rebuild the apparatus with these decisions")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from .case import CaseError, load_case
    from .report import ReportError, write_combined, write_report
    from .report.figure import available as figure_available

    tables = []
    try:
        for path in args.cases:
            case = load_case(path)
            paths, t = write_report(case)
            tables.append(t)
            counts = ", ".join(f"{k} {len(v)} rows" for k, v in t.items() if k != "figure")
            print(f"{case.id}: {counts}")
            print("  wrote " + ", ".join(str(p) for p in paths))
            if not figure_available():
                print("  note: matplotlib is not installed; the figure was not drawn", file=sys.stderr)
    except (CaseError, ReportError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.out:
        paths = write_combined(tables, args.out)
        print("combined: wrote " + ", ".join(str(p) for p in paths))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="langstemma", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"langstemma {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, ids: bool = True) -> None:
        p.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="witness manifest (YAML)")
        p.add_argument("--lock", type=Path, default=DEFAULT_LOCK, help="lock file written by `pin`")
        p.add_argument("--cache", type=Path, default=DEFAULT_CACHE, help="download cache (not committed)")
        if ids:
            p.add_argument("ids", nargs="*", help="witness or reference ids (default: all)")

    p = sub.add_parser("witnesses", help="list works, witnesses and references")
    common(p, ids=False)
    p.set_defaults(func=_cmd_witnesses)
    p = sub.add_parser("pin", help="resolve revisions, download files and write the lock file")
    common(p)
    p.set_defaults(func=_cmd_pin)
    p = sub.add_parser("fetch", help="download locked files into the cache and verify them")
    common(p)
    p.add_argument("--no-references", action="store_true", help="skip reference catalogues such as CLTS")
    p.set_defaults(func=_cmd_fetch)
    p = sub.add_parser("verify", help="check the cache against the lock file offline")
    common(p)
    p.set_defaults(func=_cmd_verify)
    p = sub.add_parser("check", help="run the collations of a case and report what the scribes explain")
    common(p, ids=False)
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("--collation", action="append", help="run only this collation (repeatable)")
    p.add_argument("--accepted-only", action="store_true", help="use only accepted conventions")
    p.add_argument("--no-conventions", action="store_true", help="use no conventions: the published scheme alone")
    p.add_argument("--details", type=int, default=0, metavar="N", help="show N residual correspondences per doculect")
    p.add_argument("--losses", type=int, default=0, metavar="N",
                   help="show the N largest merges of the preset (designed loss) per doculect")
    p.add_argument("--induce", type=int, default=0, metavar="MIN",
                   help="list candidate conventions that occur at least MIN times per doculect")
    p.set_defaults(func=_cmd_check)
    p = sub.add_parser("apparatus", help="pre-code every locus and write the apparatus CSV")
    common(p, ids=False)
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("--collation", action="append", help="only this collation (repeatable)")
    p.add_argument("--accepted-only", action="store_true", help="use only accepted conventions")
    p.set_defaults(func=_cmd_apparatus)
    p = sub.add_parser("alignment", help="write the alignment table (loci x layers) and its reading classes")
    common(p, ids=False)
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("--accepted-only", action="store_true", help="use only accepted conventions")
    p.set_defaults(func=_cmd_alignment)

    p = sub.add_parser("archetype", help="export or import the list of loci to check in the printed source")
    common(p, ids=False)
    p.add_argument("action", choices=["export", "import"])
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("file", type=Path, nargs="?",
                   help="workbook path (default for export: sample.xlsx next to the sample CSV, or sample-en.xlsx)")
    p.add_argument("--reviewer", help="import: name recorded with new readings (required)")
    p.add_argument("--lang", choices=["zh", "en"], default="zh", help="export: language of the workbook")
    p.set_defaults(func=_cmd_archetype)

    p = sub.add_parser("stemma", help="build the stemma of a case: measures per edge, agreement, drawing")
    common(p, ids=False)
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("--accepted-only", action="store_true", help="use only accepted conventions")
    p.set_defaults(func=_cmd_stemma)

    p = sub.add_parser("metrics", help="compute the loss and visibility measures of a case")
    common(p, ids=False)
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("--accepted-only", action="store_true", help="use only accepted conventions")
    p.set_defaults(func=_cmd_metrics)

    p = sub.add_parser("census", help="count the lists of a dataset that come from other public datasets")
    common(p, ids=False)
    p.add_argument("census", type=Path, help="census directory or census.yaml")
    p.set_defaults(func=_cmd_census)

    p = sub.add_parser("explain", help="show how one locus was projected, segment by segment")
    common(p, ids=False)
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("--collation", required=True)
    p.add_argument("--doculect", required=True)
    p.add_argument("--concept", help="Concepticon id")
    p.add_argument("--gloss", help="gloss, for example WATER")
    p.add_argument("--accepted-only", action="store_true")
    p.set_defaults(func=_cmd_explain)
    p = sub.add_parser("review", help="export, import or translate the review workbook")
    common(p, ids=False)
    p.add_argument("action", choices=["export", "import", "translate"])
    p.add_argument("case", type=Path, help="case directory or case.yaml")
    p.add_argument("file", type=Path, nargs="?",
                   help="workbook path (default for export: apparatus/review-workbook.xlsx, or -en.xlsx with --lang en)")
    p.add_argument("output", type=Path, nargs="?", help="translate: path of the English copy")
    p.add_argument("--reviewer", help="import: name recorded in the review log (required)")
    p.add_argument("--sample-collation", action="append",
                   help="draw the sample only from this collation (repeatable; default: all)")
    p.add_argument("--lang", choices=["zh", "en"], default="zh", help="export: language of the instructions and codes")
    p.add_argument("--force", action="store_true", help="export, translate: replace an existing file")
    p.set_defaults(func=_cmd_review)

    p = sub.add_parser("report", help="write the tables of a case report (variant types, apparatus excerpt, visibility)")
    p.add_argument("cases", type=Path, nargs="+", help="case directories or case.yaml files")
    p.add_argument("--out", type=Path, help="also write tables that join all the cases into this directory")
    p.set_defaults(func=_cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ManifestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
