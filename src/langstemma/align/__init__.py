"""Alignment: loci (doculect and concept) and pairwise alignment of symbols.

Other aligners (dictionary entries, sentence pairs, MinHash for corpora)
are planned for later versions.
"""

from .segments import align, asjp_symbols, correspondences, similarity

__all__ = ["align", "asjp_symbols", "correspondences", "similarity"]
