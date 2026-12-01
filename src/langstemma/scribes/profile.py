"""Scribe models defined by an orthography profile.

Lexibank converts source transcriptions into BIPA segments with
orthography profiles (Moran and Cysouw 2018): a table of graphemes and the
segments they stand for. When a witness ships its profile, that profile is
the exact rule set of the conversion, so it can serve directly as a scribe
model. Examples: the profile of lexibank/asjp re-expands ASJP code into
BIPA; the profile of lexibank/polyglottaafricana converts Koelle's
notation.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ProfileScribe:
    """Apply an orthography profile word by word.

    Each word is wrapped in ``^`` and ``$`` before tokenising, as Lexibank
    does, so that profiles can define graphemes at word edges. Segments
    mapped to ``NULL`` are removed. Words are joined with ``+``. The
    ``segments`` package works in NFD; the output is returned in NFC, the
    form used in CLDF datasets.
    """

    path: Path
    column: str = "IPA"
    id: str = "profile"
    version: str = "unversioned"

    def __post_init__(self) -> None:
        from segments import Profile, Tokenizer

        self.path = Path(self.path)
        self._tokenizer = Tokenizer(profile=Profile.from_file(str(self.path)))

    def segments(self, form: str) -> list[str]:
        out: list[str] = []
        for i, word in enumerate(form.split()):
            if i:
                out.append("+")
            tokens = self._tokenizer("^" + word + "$", column=self.column).split()
            out.extend(unicodedata.normalize("NFC", t) for t in tokens if t != "NULL")
        return out

    def project(self, form: str) -> str:
        return " ".join(self.segments(form))
