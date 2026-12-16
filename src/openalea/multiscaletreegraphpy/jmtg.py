from __future__ import annotations

import sys

from . import load_julia_packages

jmtg = load_julia_packages("MultiScaleTreeGraph")

sys.modules[__name__] = jmtg  # mutate myself
