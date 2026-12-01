"""langstemma: textual criticism for reused language datasets.

The package treats copies of a language dataset as a textual tradition.
Each copy is a witness with one or more layers; each change between
layers or witnesses is an edge with an explicit scribe model. Differences
that a scribe model explains count as designed loss; the rest go into a
critical apparatus and inform a stemma.
"""

__version__ = "0.1.0"
