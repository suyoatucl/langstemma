"""Columns, codes and facets of the critical apparatus."""

from __future__ import annotations

# Columns of apparatus.csv, in order.
COLUMNS = [
    "id", "case", "collation", "doculect", "concept", "gloss", "downstream_concept",
    "upstream", "expected", "downstream", "similarity", "precode", "flags", "rules",
    "type", "prior_type", "level", "greg", "cause", "reversible", "weight", "departs", "rationale",
    "archetype_reading", "archetype_page",
    "coder", "coded_on", "status", "reviewer", "reviewed_on", "review_note",
]

# Columns the reviewer may change (in the workbook).
REVIEW_FIELDS = ["type", "level", "greg", "cause", "reversible", "weight", "departs", "rationale",
                 "archetype_reading", "archetype_page", "status", "review_note"]

# Variant types: code -> (label, level, greg, cause, reversible, weight).
TYPES: dict[str, tuple[str, str, str, str, str, str]] = {
    "NONE": ("no variant", "", "", "", "", ""),
    "TD": ("tone deletion", "form", "substantive", "design", "no", "polygenetic"),
    "TS": ("tone sandhi lost", "form", "substantive", "design", "no", "polygenetic"),
    "SM": ("segment merger", "form", "substantive", "design", "no", "polygenetic"),
    "RE": ("re-expansion", "form", "substantive", "design", "no", "polygenetic"),
    "SG": ("segmentation", "form", "accidental", "choice", "yes", "unknown"),
    "NT": ("notation", "form", "accidental", "choice", "yes", "unknown"),
    "CV": ("transcriber habit", "form", "accidental", "habit", "yes", "conjunctive"),
    "EN": ("encoding", "form", "accidental", "error", "yes", "unknown"),
    "IN": ("inconsistency between layers", "form", "substantive", "unknown", "unknown", "unknown"),
    "LX": ("different word", "meaning", "substantive", "choice", "n.a.", "unknown"),
    "SL": ("choice among synonyms", "meaning", "substantive", "choice", "n.a.", "unknown"),
    "MO": ("added or dropped affix", "meaning", "substantive", "choice", "n.a.", "unknown"),
    "MP": ("misplacement", "meaning", "substantive", "error", "yes", "conjunctive"),
    "OM": ("omission", "meaning", "substantive", "unknown", "n.a.", "unknown"),
    "AD": ("addition", "meaning", "substantive", "unknown", "n.a.", "unknown"),
    "TY": ("typing error", "form", "substantive", "error", "yes", "separative"),
    "EM": ("emendation", "form", "substantive", "choice", "yes", "polygenetic"),
    "UL": ("loss in an upstream layer", "form", "substantive", "design", "no", "polygenetic"),
    "ID": ("language identity", "identity", "substantive", "unknown", "yes", "unknown"),
    "AT": ("attribution", "paratext", "substantive", "unknown", "yes", "unknown"),
    "LC": ("licence", "paratext", "substantive", "unknown", "n.a.", "unknown"),
    "PV": ("statement of source", "paratext", "substantive", "unknown", "yes", "unknown"),
}

FACETS = {
    "level": ["form", "meaning", "identity", "paratext"],
    "greg": ["substantive", "accidental"],
    "cause": ["design", "habit", "error", "choice", "unknown"],
    "reversible": ["yes", "no", "n.a.", "unknown"],
    "weight": ["polygenetic", "conjunctive", "separative", "unknown"],
}

# Which side of a row departs from the reading of the printed source, at a
# locus checked against it (empty: not checked).
#   upstream    the upstream reading departs; the downstream agrees with the source
#   downstream  the downstream reading departs; the upstream agrees with the source
#   both        both readings depart from the source
# On an edge measured through a stand-in layer (``measured_through`` in the
# stemma file), rows marked ``upstream`` are variants of the stand-in and are
# left out of the edge's counts.
DEPARTS = ["upstream", "downstream", "both"]

# Status of a row.
#   auto        coded automatically; open to sampled review
#   pending     needs a first pass by a coder
#   first-pass  coded with a rationale, awaiting review
#   revised     first pass revised after the check against the printed source, awaiting review
#   reviewed    the reviewer accepted the code
#   changed     the reviewer changed the code
#   query       to be discussed
STATUSES = ["auto", "pending", "first-pass", "revised", "reviewed", "changed", "query"]

# Default type for each pre-code; None leaves the type for the coder.
DEFAULT_TYPE = {
    "identical": "NONE", "designed": None, "habit": "CV", "misplaced": "MP", "affix": "MO",
    "residual": None, "different-word": "LX", "layer": "IN", "upstream-missing": "AD",
}
AUTO_PRECODES = ("identical", "designed", "habit")

# Types that scribe models produce: rows with these types are automatic, not variants.
AUTOMATIC_TYPES = ("NONE", "TD", "TS", "SM", "RE", "NT", "CV")


def is_variant(row: dict) -> bool:
    """Whether a row records a variant.

    A row is a variant when the scribe model does not explain it, or when a
    reviewer recoded an automatic row with a type that scribe models do not
    produce (for example a habit row found to be a typing error). Automatic
    rows that a reviewer accepted in the sample stay automatic.
    """
    if row["precode"] not in AUTO_PRECODES:
        return True
    return row["status"] == "changed" and row["type"] not in AUTOMATIC_TYPES
