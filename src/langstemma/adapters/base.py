"""The common record that every reader produces."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Record:
    """One row of a witness: the readings of one form in each of its layers.

    ``doculect`` and ``concept`` are the witness's own identifiers. The case
    file maps them to the shared alignment space (see :mod:`langstemma.case`).
    """

    witness: str
    row: str
    doculect: str
    concept: str
    layers: dict[str, str]
    concepticon: str | None = None
    gloss: str | None = None
    extra: dict[str, str] = field(default_factory=dict)


class AdapterError(ValueError):
    pass
