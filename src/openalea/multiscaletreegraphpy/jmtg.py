from __future__ import annotations

import sys

from juliacall import Main

from . import load_julia_packages

load_julia_packages("MultiScaleTreeGraph")

jmtg = Main.seval("""
    module _multiscaletreegraph
      using MultiScaleTreeGraph
    end
    _multiscaletreegraph
                 """)
sys.modules[__name__] = jmtg  # mutate myself
