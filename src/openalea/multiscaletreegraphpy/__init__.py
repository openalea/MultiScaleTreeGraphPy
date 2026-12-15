from __future__ import annotations

import logging
import shutil
from typing import Any

logger = logging.getLogger(__name__)

__all__ = ["julia_to_openalea", "openalea_to_julia"]

# juliacall must be loaded after `_ensure_julia_installed()` is run,
# so this import is in `load_julia_packages()`
# from juliacall import Main


# def _find_julia() -> str | None:
#     # First check PATH
#     julia = shutil.which("julia")
#     if julia:
#         return julia
#
#     # Then check JuliaCall's installation
#     try:
#         from juliapkg import find_julia
#
#         return find_julia()
#     except Exception:
#         return None
#
#
# def _ensure_julia_installed() -> None:
#     julia = _find_julia()
#
#     if julia:
#         return julia
#     msg = "Julia is not installedPlease install Julia manually or configure juliapkg"
#     raise RuntimeError(msg)
#


# TODO: upstream this function or an alternative into juliacall
def load_julia_packages(*names: str) -> Any:
    """
    Load Julia packages and return references to them, automatically installing julia and
    the packages as necessary.
    """
    # _ensure_julia_installed()

    script = """import Pkg
    try
        import {0}
    catch e
        e isa ArgumentError || throw(e)
        Pkg.add([{1}])
        import {0}
    end
    {0}""".format(", ".join(names), ", ".join(f'"{name}"' for name in names))

    # Unfortunately, `seval` doesn't support multi-line strings
    script = script.replace("\n", ";")

    from juliacall import Main

    return Main.seval(script)


from .interop import julia_to_openalea, openalea_to_julia
