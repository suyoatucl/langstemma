"""Scribe models.

- :mod:`.engine`: the rule engine (modifiers, mapping rules, scoped
  conventions, ordered rewrites) and loss profiles;
- :mod:`.text`: text scribes, ordered rules on the reading as a string;
- :mod:`.soundclass`: sound-class scribes (classes from CLTS);
- :mod:`.profile`: scribe models given by an orthography profile;
- :mod:`.induce`: candidate conventions from residual differences;
- ``presets/``: rule files shipped with the package; the key ``kind``
  (engine, text or soundclass) says which scribe reads them.
"""

from .engine import Projection, Scribe, ScribeError, builtin_preset, loss_profile, preset_names
from .profile import ProfileScribe
from .soundclass import SoundClassScribe
from .text import TextScribe

__all__ = ["Projection", "ProfileScribe", "Scribe", "ScribeError", "SoundClassScribe", "TextScribe",
           "builtin_preset", "loss_profile", "preset_names"]
