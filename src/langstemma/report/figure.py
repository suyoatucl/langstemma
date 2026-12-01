"""V3 as a figure: one bar per edge, split by the cause of the rows.

Each bar is one whole, the loci of an edge, split into parts in a fixed order:
no difference, then the five causes (design, habit, error, choice, unknown),
then the faults of a stand-in layer, which the stemma leaves out. A part's
share is printed inside it when the text fits; the legend names the parts,
and the table ``variant-types.csv`` keeps every number.

The colours of the causes are the first five slots of a categorical palette
that was checked for colour-vision deficiency in this order (adjacent pairs);
four of them are below 3:1 against white, so the shares are printed and the
table is always written. "No difference" is a neutral grey; the stand-in part
is a light grey with a 45-degree texture.

matplotlib is an optional dependency (``pip install -e ".[figures]"``);
without it, ``langstemma report`` writes the tables only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e7e7e7", "#ffffff"
PARTS = [  # (key in a V3 row, legend label, fill, text colour inside the fill)
    ("no_difference", "No difference", "#d9d9d9", "#191919"),
    ("design", "Design", "#257de0", "#ffffff"),
    ("habit", "Habit", "#f47230", "#ffffff"),
    ("error", "Error", "#00b894", "#ffffff"),
    ("choice", "Choice", "#f2a600", "#0b0b0b"),
    ("unknown", "Unknown", "#ee7fac", "#ffffff"),
    ("stand_in", "Fault of the stand-in (left out)", "#f2f2f2", "#191919"),
]
FONT = "DejaVu Sans"


def available() -> bool:
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


def figure_rows(case_rows: list[dict[str, Any]], spec: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The V3 rows to draw, in order, with their labels.

    ``spec`` is the case file's ``report.figure`` block: ``edges`` lists
    ``{collation, label}`` in drawing order. Without it, every edge with rows in
    the apparatus is drawn under its V3 name.
    """
    coded = [r for r in case_rows if r.get("in_apparatus") == "yes"]
    if not spec or not spec.get("edges"):
        return [dict(r, label=r["edge"]) for r in coded]
    by_collation = {r["collation"]: r for r in coded}
    out = []
    for e in spec["edges"]:
        r = by_collation.get(e["collation"])
        if r is None:
            raise ValueError(f"report.figure: no coded edge for collation {e['collation']!r}")
        out.append(dict(r, label=e.get("label") or r["edge"]))
    return out


def _pct(n: int, total: int) -> str:
    share = 100 * n / total
    return f"{share:.0f}%" if share >= 1 else "<1%"


def draw_variant_types(entries: list[dict[str, Any]], stem: Path, title: str | None = None,
                       formats: Iterable[str] = ("svg", "png"), width: float = 6.3) -> list[Path]:
    """Draw one bar per edge. ``entries`` holds V3 rows with a ``label``, or ``{"heading": text}``.

    Writes ``stem.<format>`` for each format (PNG at 300 dpi) and returns the paths.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    plt.rcParams.update({"font.family": FONT, "font.size": 8, "svg.fonttype": "none", "pdf.fonttype": 42,
                         "hatch.linewidth": 0.6, "svg.hashsalt": "langstemma"})  # fixed ids: reruns give the same SVG
    row_h, head_h, bar_h = 0.40, 0.30, 0.20   # inches: a bar row, a heading row, the bar itself
    left, right, pad = 2.05, 0.70, 0.08         # inches: edge labels, n, outer margin
    plot_w = width - left - right
    heights = [head_h if "heading" in e else row_h for e in entries]
    total_h = sum(heights)
    present = [key for key, *_ in PARTS if any(int(e.get(key) or 0) for e in entries if "heading" not in e)]
    items = [p for p in PARTS if p[0] in present]
    # legend rows: items flow left to right across the plot width
    char_w, sw_w, item_gap = 7.5 * 0.55 / 72, 0.14, 0.22
    legend_rows, line, used = [], [], 0.0
    for it in items:
        w = sw_w + 0.06 + len(it[1]) * char_w
        if line and used + w > width - 2 * pad:
            legend_rows.append(line)
            line, used = [], 0.0
        line.append((it, w))
        used += w + item_gap
    if line:
        legend_rows.append(line)
    title_h = 0.30 if title else 0.0
    legend_h = 0.22 * len(legend_rows) + 0.12
    fig_h = pad + title_h + total_h + 0.22 + legend_h + pad
    fig = plt.figure(figsize=(width, fig_h))
    ax = fig.add_axes((left / width, (pad + legend_h + 0.22) / fig_h, plot_w / width, total_h / fig_h))
    ax.set_xlim(0, 1)
    ax.set_ylim(total_h, 0)  # y runs down, in inches
    ax.axis("off")
    first_bar = next((sum(heights[:i]) for i, e in enumerate(entries) if "heading" not in e), 0.0)
    for x in (0.25, 0.5, 0.75):
        ax.plot([x, x], [first_bar, total_h], color=GRID, lw=0.6, zorder=0, solid_capstyle="butt")
    for x in (0, 0.25, 0.5, 0.75, 1):
        ax.text(x, total_h + 0.07, f"{x:.0%}", ha="center", va="top", fontsize=7, color=INK_2)
    gap = 1.0 / 72 / plot_w  # about 1 pt of surface between parts, in x units
    y = 0.0
    for e, h in zip(entries, heights):
        if "heading" in e:
            fig.text(pad / width, 1 - (pad + title_h + y + h * 0.62) / fig_h, e["heading"], ha="left",
                     va="center", fontsize=8, fontweight="bold", color=INK)
            y += h
            continue
        total = int(e["loci"])
        y0 = y + (h - bar_h) / 2
        x = 0.0
        for key, _, fill, text_colour in PARTS:
            n = int(e.get(key) or 0)
            if not n:
                continue
            w = n / total
            draw_w = max(w - gap, 0.0015)
            r_in = min(2.2 / 72, draw_w * plot_w / 2, bar_h / 2)  # corner radius in inches
            patch = FancyBboxPatch((x, y0), draw_w, bar_h, boxstyle=f"round,pad=0,rounding_size={r_in / plot_w}",
                                   mutation_aspect=plot_w, linewidth=0, facecolor=fill, zorder=2,
                                   hatch="////" if key == "stand_in" else None,
                                   edgecolor="#8c8c8c" if key == "stand_in" else "none")
            ax.add_patch(patch)
            label = _pct(n, total)
            if draw_w * plot_w * 72 >= len(label) * 4.3 + 7:  # print the share only if it fits, with padding
                ax.text(x + 3 / 72 / plot_w, y0 + bar_h / 2, label, ha="left", va="center", fontsize=7,
                        color=text_colour, zorder=4)
            x += w
        ax.text(-0.025, y0 + bar_h / 2, e["label"], ha="right", va="center", fontsize=8, color=INK)
        ax.text(1.02, y0 + bar_h / 2, f"n = {total:,}", ha="left", va="center", fontsize=7.5, color=INK_2)
        y += h
    # legend: one swatch and name per part present, in block order
    lax = fig.add_axes((0, 0, 1, 1))
    lax.set_xlim(0, width)
    lax.set_ylim(0, fig_h)
    lax.axis("off")
    for i, row in enumerate(legend_rows):
        cy = pad + legend_h - 0.17 - i * 0.22
        cx = pad
        for (key, lbl, fill, _), w in row:
            lax.add_patch(FancyBboxPatch((cx, cy - 0.055), sw_w, 0.11, boxstyle="round,pad=0,rounding_size=0.02",
                                         linewidth=0, facecolor=fill, hatch="////" if key == "stand_in" else None,
                                         edgecolor="#8c8c8c" if key == "stand_in" else "none"))
            lax.text(cx + sw_w + 0.06, cy, lbl, ha="left", va="center", fontsize=7.5, color=INK_2)
            cx += w + item_gap
    if title:
        fig.text(pad / width, 1 - (pad + title_h / 2) / fig_h, title, ha="left", va="center", fontsize=9, color=INK)
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        out = stem.with_suffix(f".{fmt}")
        meta = {"svg": {"Date": None}, "pdf": {"CreationDate": None}}.get(fmt)  # no date: reruns give the same file
        fig.savefig(out, dpi=300, facecolor=SURFACE, metadata=meta)
        paths.append(out)
    plt.close(fig)
    return paths
