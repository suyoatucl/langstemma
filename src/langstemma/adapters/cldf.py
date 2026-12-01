"""Read CLDF wordlists.

A light reader driven by ``cldf-metadata.json``: it finds the FormTable,
LanguageTable and ParameterTable, resolves columns by their CLDF property
URLs, and streams the forms with the standard ``csv`` module. This is fast
enough for the 51 MB forms table of ASJP and needs no further dependency.
For full validation use ``pycldf``.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from .base import AdapterError, Record

TERMS = "http://cldf.clld.org/v1.0/terms.rdf#"
FALLBACK = {"id": "ID", "languageReference": "Language_ID", "parameterReference": "Parameter_ID",
            "value": "Value", "form": "Form", "segments": "Segments", "source": "Source",
            "concepticonReference": "Concepticon_ID", "glottocode": "Glottocode", "name": "Name"}
LAYERS = (("Value", "value"), ("Form", "form"), ("Segments", "segments"))


@dataclass
class Table:
    path: Path
    columns: dict[str, str]  # CLDF term -> column name
    separators: dict[str, str]  # column name -> list separator

    def col(self, term: str) -> str | None:
        return self.columns.get(term) or None


@dataclass
class CLDFWordlist:
    directory: Path
    metadata: dict
    forms: Table
    languages: Table | None
    parameters: Table | None

    @classmethod
    def open(cls, metadata_file: str | Path) -> "CLDFWordlist":
        metadata_file = Path(metadata_file)
        if metadata_file.is_dir():
            metadata_file = metadata_file / "cldf-metadata.json"
        try:
            md = json.loads(metadata_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AdapterError(f"cannot read CLDF metadata {metadata_file}: {exc}") from exc
        tables = {}
        for t in md.get("tables", []):
            kind = str(t.get("dc:conformsTo", "")).rsplit("#", 1)[-1] or Path(t["url"]).stem
            columns, seps = {}, {}
            for c in t.get("tableSchema", {}).get("columns", []):
                prop = str(c.get("propertyUrl", ""))
                term = prop[len(TERMS):] if prop.startswith(TERMS) else None
                if term:
                    columns[term] = c["name"]
                if c.get("separator"):
                    seps[c["name"]] = c["separator"]
            for term, name in FALLBACK.items():
                if term not in columns and any(c.get("name") == name for c in t.get("tableSchema", {}).get("columns", [])):
                    columns[term] = name
            tables[kind] = Table(metadata_file.parent / t["url"], columns, seps)
        if "FormTable" not in tables:
            raise AdapterError(f"{metadata_file}: no FormTable")
        return cls(metadata_file.parent, md, tables["FormTable"], tables.get("LanguageTable"),
                   tables.get("ParameterTable"))

    @staticmethod
    def _rows(table: Table) -> Iterator[dict[str, str]]:
        with open(table.path, encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)

    def languages_by_id(self) -> dict[str, dict[str, str]]:
        if not self.languages:
            return {}
        key = self.languages.col("id") or "ID"
        return {r[key]: r for r in self._rows(self.languages)}

    def parameters_by_id(self) -> dict[str, dict[str, str]]:
        if not self.parameters:
            return {}
        key = self.parameters.col("id") or "ID"
        return {r[key]: r for r in self._rows(self.parameters)}

    def records(self, witness: str, doculects: Iterable[str] | None = None) -> Iterator[Record]:
        """Yield one record per form, optionally only for some doculects."""
        wanted = set(doculects) if doculects is not None else None
        f = self.forms
        lang_col, par_col, id_col = f.col("languageReference"), f.col("parameterReference"), f.col("id")
        if not lang_col or not par_col:
            raise AdapterError(f"{f.path}: FormTable lacks language or parameter references")
        params = self.parameters_by_id()
        cid_col = self.parameters.col("concepticonReference") if self.parameters else None
        name_col = (self.parameters.col("name") if self.parameters else None) or "Name"
        layer_cols = [(layer, f.col(term)) for layer, term in LAYERS if f.col(term)]
        for row in self._rows(f):
            lang = row[lang_col]
            if wanted is not None and lang not in wanted:
                continue
            pid = row[par_col]
            p = params.get(pid, {})
            extra = {k: v for k, v in row.items()
                     if k not in {lang_col, par_col, id_col} | {c for _, c in layer_cols} and v}
            yield Record(witness=witness, row=row.get(id_col, ""), doculect=lang, concept=pid,
                         layers={layer: row.get(col, "") for layer, col in layer_cols},
                         concepticon=(p.get(cid_col) or None) if cid_col else None,
                         gloss=p.get(name_col), extra=extra)
