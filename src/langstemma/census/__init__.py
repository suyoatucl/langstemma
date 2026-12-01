"""Census of reused sources: which lists of a large dataset come from other public datasets.

See :mod:`.core`. A census is defined in a YAML file (``census.yaml``)
that names the dataset, the groups of sources to look for, the relation
type of each group and the other public witness. Exceptions found when
the matches were checked by hand go in ``checks.yaml``.
"""

from .core import CensusError, load_census, parse_bibtex, run_census, write_census

__all__ = ["CensusError", "load_census", "parse_bibtex", "run_census", "write_census"]
