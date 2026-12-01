"""The codebook: docs/typology.md, the Chinese table and the schema cover the same codes."""

import re
from pathlib import Path

from langstemma.apparatus import codebook as cb
from langstemma.apparatus.schema import DEPARTS, FACETS, STATUSES, TYPES
from langstemma.apparatus.workbook import DECISIONS

DOC = Path(__file__).resolve().parents[1] / "docs" / "typology.md"


def test_chinese_table_covers_every_code():
    assert set(cb.TYPES_ZH) == set(TYPES)
    for facet, values in FACETS.items():
        assert set(cb.FACETS_ZH[facet][2]) == set(values)
    assert set(cb.DEPARTS_ZH) == set(DEPARTS) | {""}
    assert set(cb.STATUSES_ZH) == set(STATUSES)
    assert set(cb.DECISIONS_ZH) == set(DECISIONS)


def test_english_table_covers_every_code():
    assert set(cb.TYPES_EN) == set(TYPES)
    for facet, values in FACETS.items():
        assert set(cb.FACETS_EN[facet][1]) == set(values)
    assert set(cb.DEPARTS_EN) == set(DEPARTS) | {""}
    assert set(cb.STATUSES_EN) == set(STATUSES)
    assert set(cb.DECISIONS_EN) == set(DECISIONS)
    assert set(cb.PRECODES_EN) == set(cb.PRECODES_ZH)
    assert set(cb.FLAGS_EN) == {k.replace("<概念>", "<concept>") for k in cb.FLAGS_ZH}


def test_english_codebook_matches_the_schema():
    text = DOC.read_text(encoding="utf-8")
    rows = re.findall(r"^\| `([A-Z]+)` \| ([^|]+) \| ([^|]+) \|$", text, flags=re.M)
    table = {code: (name.strip(), defaults.strip()) for code, name, defaults in rows}
    assert set(table) == set(TYPES)
    for code, (label, *facets) in TYPES.items():
        name, defaults = table[code]
        assert name == label
        assert defaults == (", ".join(facets) if code != "NONE" else "(none)")
    for code in TYPES:
        assert f"**`{code}`," in text  # each type is defined in prose too
    for values in FACETS.values():
        for v in values:
            assert f"`{v}`" in text
    for v in DEPARTS + STATUSES + DECISIONS:
        assert f"`{v}`" in text
