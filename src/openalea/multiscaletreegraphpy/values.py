from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any

import numpy as np


class ConversionError(ValueError):
    """Raised when a value is not a standard type convertible by juliacall/pythoncall."""


# Booleans are handled as their own category, not scalars: juliacall converts Python
# ``bool`` to a native Julia ``Bool``, but maps ``numpy.bool_`` to a 0-dim array, so
# booleans must be normalized to native Python ``bool`` before crossing the boundary.
_BOOL_TYPES = (bool, np.bool_)

_INVARIANT_TYPES = (
    int,
    float,
    str,
    bytes,
    datetime.date,
    datetime.datetime,
    datetime.time,
    datetime.timedelta,
    np.integer,
    np.floating,
    np.ndarray,
)


def _is_bool(x: Any) -> bool:
    return isinstance(x, _BOOL_TYPES)


def _is_invariant(x: Any) -> bool:
    return x is None or isinstance(x, _INVARIANT_TYPES)


def to_julia(x: Any) -> Any:
    """Validate ``x`` is a standard type and pass it through for juliacall to convert.

    juliacall/pythoncall already convert every standard Python type to its Julia
    counterpart automatically (scalars, datetime, numpy arrays, list/tuple/dict),
    including numpy integer and floating scalars (mapped to native ``Int64`` /
    ``Float64``). Booleans are the one exception and are normalized to native Python
    ``bool``: juliacall maps ``np.bool_`` to a 0-dim array rather than a Julia
    ``Bool``. Only the whitelisted standard types are accepted; anything else raises
    :class:`ConversionError`.
    """
    if _is_bool(x):
        return bool(x)
    if _is_invariant(x) or isinstance(x, (Mapping, list, tuple)):
        return x
    msg = f"cannot convert value of type {type(x)}: only standard types are supported"
    raise ConversionError(msg)


def from_julia(v: Any) -> Any:
    """Convert a Julia value back to Python, relying on pythoncall automatic conversion.

    Standard values come back already converted to native Python by pythoncall. The
    only remaining work is normalizing booleans to native Python ``bool`` and
    unwrapping container wrappers (e.g. ``juliacall.DictValue`` for Julia dicts) into
    native Python containers. Anything else raises :class:`ConversionError`.
    """
    if _is_bool(v):
        return bool(v)
    if _is_invariant(v):
        return v
    if isinstance(v, dict):
        return {str(k).lstrip(":"): from_julia(val) for k, val in v.items()}
    if hasattr(v, "keys") and hasattr(v, "values") and hasattr(v, "__getitem__"):
        return {str(k).lstrip(":"): from_julia(v[k]) for k in v}
    if hasattr(v, "__iter__") and not isinstance(v, (str, bytes)):
        return [from_julia(i) for i in v]
    msg = f"cannot convert value of type {type(v)}: only standard types are supported"
    raise ConversionError(msg)
