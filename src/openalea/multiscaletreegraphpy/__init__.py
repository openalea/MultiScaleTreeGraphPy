from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

__all__ = ["julia_to_openalea", "openalea_to_julia"]


# TODO: upstream this function or an alternative into juliacall
def load_julia_packages(*names: str):
    """
    Load Julia packages and return references to them, automatically installing julia and
    the packages as necessary.
    """

    from juliacall import Main

    return Main.seval(
        "; ".join(f"import {name}" for name in names) + "; " + ", ".join(names)
    )


from .interop import julia_to_openalea, openalea_to_julia
