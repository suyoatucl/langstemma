"""Core entities shared by all modules.

The model is deliberately small. Works, editions and witnesses are
declared in the witness manifest (see :mod:`langstemma.manifest`). The
classes below describe what collation works on: readings at a locus in a
given layer of a witness, and the edges that connect layers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Doculect:
    """A language variety as one witness records it."""

    id: str
    name: str
    glottocode: str | None = None


@dataclass(frozen=True)
class Concept:
    """A unit of meaning, ideally linked to Concepticon."""

    id: str
    gloss: str
    concepticon_id: str | None = None


@dataclass(frozen=True)
class Locus:
    """The unit of alignment. For wordlists: one doculect and one concept.

    Both values are identifiers in the case's alignment space, after the
    doculect and concept crosswalks have been applied.
    """

    doculect: str
    concept: str


@dataclass(frozen=True)
class LayerRef:
    """A layer inside a witness, such as ``("asjp", "Form")``."""

    witness: str
    layer: str

    def __str__(self) -> str:
        return f"{self.witness}:{self.layer}"


@dataclass(frozen=True)
class Reading:
    """One form found at a locus in one layer.

    ``segments`` holds the tokenised form when the layer provides one.
    ``row`` points back to the source row (for example a CLDF form ID).
    """

    locus: Locus
    layer: LayerRef
    form: str
    segments: tuple[str, ...] | None = None
    row: str | None = None


class Evidence(str, Enum):
    """How an edge is known."""

    DECLARED = "declared"  # stated in metadata or documentation
    INFERRED = "inferred"  # shown by shared variants in the data
    BOTH = "both"


@dataclass(frozen=True)
class Edge:
    """A derivation from one layer to another, inside or across witnesses."""

    source: LayerRef
    target: LayerRef
    scribe: str | None = None  # identifier and version of the scribe model
    evidence: Evidence = Evidence.DECLARED
    notes: tuple[str, ...] = field(default_factory=tuple)
