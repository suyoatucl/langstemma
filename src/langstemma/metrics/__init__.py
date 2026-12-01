"""Loss and visibility measures (README, section 1.7); see :mod:`.core`."""

from .core import (author_matches, lost_contrasts, merged_oppositions, pseudo_precision, recoverability,
                   visibility)

__all__ = ["author_matches", "lost_contrasts", "merged_oppositions", "pseudo_precision", "recoverability",
           "visibility"]
