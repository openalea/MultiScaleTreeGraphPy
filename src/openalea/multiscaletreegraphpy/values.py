from __future__ import annotations

import datetime
from collections.abc import Callable, Mapping
from typing import Any

import numpy as np


class ConversionError(ValueError):
    """Raised when a value is not a standard type convertible by juliacall/pythoncall."""


# Converters for non-standard types registered by other packages (e.g. openalea.plantgeompy
# registers geometry converters). A converter receives the value and must
# return the converted value or raise :class:`ConversionError`.
_TO_JULIA_HOOKS: list[Callable[[Any], Any]] = []
_FROM_JULIA_HOOKS: list[Callable[[Any], Any]] = []


def register_to_julia(converter: Callable[[Any], Any]) -> None:
    """Register a converter for Python values that are not standard types.

    The converter is tried in registration order when :func:`to_julia` is called on
    a value it does not recognize, before :class:`ConversionError` is raised.
    Registering the same converter twice is a no-op.
    """
    if converter not in _TO_JULIA_HOOKS:
        _TO_JULIA_HOOKS.append(converter)


def register_from_julia(converter: Callable[[Any], Any]) -> None:
    """Register a converter for Julia values that are not standard types.

    The converter is tried in registration order when :func:`from_julia` is called on
    a value it does not recognize, before :class:`ConversionError` is raised.
    Registering the same converter twice is a no-op.
    """
    if converter not in _FROM_JULIA_HOOKS:
        _FROM_JULIA_HOOKS.append(converter)


# Booleans are handled as their own category, not scalars: juliacall converts Python
# ``bool`` to a native Julia ``Bool``, but maps ``numpy.bool_`` to a 0-dim array, so
# booleans must be first normalized to native Python ``bool``.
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
    """Validate that ``x`` is a standard type and pass it through juliacall conversion."""
    if _is_bool(x):
        return bool(x)
    if _is_invariant(x) or isinstance(x, (Mapping, list, tuple)):
        return x
    for hook in _TO_JULIA_HOOKS:
        try:
            return hook(x)
        except ConversionError:
            continue
    msg = f"cannot convert value of type {type(x)}: only standard types are supported"
    raise ConversionError(msg)


def from_julia(v: Any) -> Any:
    """Convert a Julia value back to Python, relying on pythoncall automatic conversion.

    Special case for ormalizing booleans to native Python ``bool`` and unwrapping container wrappers
    (e.g. ``juliacall.DictValue`` for Julia dicts) into native Python containers.
    Anything else raises :class:`ConversionError`.
    """
    if _is_bool(v):
        return bool(v)
    if _is_invariant(v):
        return v
    for hook in _FROM_JULIA_HOOKS:
        try:
            return hook(v)
        except ConversionError:
            continue
    if isinstance(v, dict):
        return {str(k).lstrip(":"): from_julia(val) for k, val in v.items()}
    if hasattr(v, "keys") and hasattr(v, "values") and hasattr(v, "__getitem__"):
        return {str(k).lstrip(":"): from_julia(v[k]) for k in v}
    if hasattr(v, "__iter__") and not isinstance(v, (str, bytes)):
        return [from_julia(i) for i in v]
    msg = f"cannot convert value of type {type(v)}: only standard types are supported"
    raise ConversionError(msg)
