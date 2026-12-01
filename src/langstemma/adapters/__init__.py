"""Readers that turn a witness into records.

- :mod:`.cldf`: CLDF wordlists (Value, Form and Segments layers);
- :mod:`.asjp`: the ASJP Database's own list format;
- :mod:`.tabular`: CSV, TSV and JSON Lines with a column mapping;
- :mod:`.archetype`: readings checked against a printed source.
"""

from .base import AdapterError, Record

__all__ = ["AdapterError", "Record"]
