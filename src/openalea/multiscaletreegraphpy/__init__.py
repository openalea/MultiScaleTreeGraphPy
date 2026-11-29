from __future__ import annotations

import logging
import shutil
from typing import Any

logger = logging.getLogger(__name__)

__all__ = ["julia_to_openalea", "openalea_to_julia"]

# juliacall must be loaded after `_ensure_julia_installed()` is run,
# so this import is in `load_julia_packages()`
# from juliacall import Main


def _find_julia() -> str | None:
    return shutil.which("julia")


def _ensure_julia_installed() -> None:
    if not _find_julia():
        logger.warning("No Julia version found. Installing Julia.")
        try:
            from jill.install import install_julia
        except ImportError as e:
            msg = (
                "Julia is not installed and the 'jill' package is not available. "
                "Please install Julia manually or install jill: pip install jill"
            )
            raise RuntimeError(msg) from e
        install_julia()
        if not _find_julia():
            msg = "Julia installed with jill but `julia` binary cannot be found in the path"
            raise RuntimeError(msg)


# TODO: upstream this function or an alternative into juliacall
def load_julia_packages(*names: str) -> Any:
    """
    Load Julia packages and return references to them, automatically installing julia and
    the packages as necessary.
    """
    _ensure_julia_installed()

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
