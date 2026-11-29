from __future__ import annotations

import datetime

import numpy as np
import pytest

from openalea.multiscaletreegraphpy.values import ConversionError, from_julia, to_julia


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        1,
        2.5,
        "hello",
        b"bytes",
        datetime.date(2020, 1, 2),
        datetime.datetime(2020, 1, 2, 3, 4, 5, tzinfo=datetime.UTC),
        datetime.timedelta(days=1),
        [1, 2, 3],
        (1, 2),
        {"a": 1, "b": "x"},
        np.array([1.0, 2.0]),
        np.array([1, 2, 3]),
    ],
)
def test_to_julia_passthrough_standard_types(value):
    assert to_julia(value) is value or to_julia(value) == value


def test_to_julia_passes_numpy_int_float_through():
    assert type(to_julia(np.int64(3))) is np.int64
    assert type(to_julia(np.float64(3.5))) is np.float64


def test_to_julia_normalizes_bools():
    assert to_julia(True) is True
    assert to_julia(np.bool_(True)) is True
    assert from_julia(True) is True
    assert from_julia(np.bool_(True)) is True


def test_to_julia_rejects_non_standard():
    class Custom:
        pass

    with pytest.raises(ConversionError):
        to_julia(Custom())
    with pytest.raises(ConversionError):
        to_julia({1, 2, 3})


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        1,
        2.5,
        "hello",
        b"bytes",
        datetime.date(2020, 1, 2),
        datetime.datetime(2020, 1, 2, 3, 4, 5, tzinfo=datetime.UTC),
        datetime.timedelta(days=1),
        np.array([1.0, 2.0]),
    ],
)
def test_from_julia_native_passthrough(value):
    if isinstance(value, np.ndarray):
        assert np.array_equal(from_julia(value), value)
    else:
        assert from_julia(value) == value


def test_from_julia_dict_like():
    assert from_julia({"a": 1, "b": [1, 2]}) == {"a": 1, "b": [1, 2]}


class _FakeDictValue:
    def __iter__(self):
        return iter(("x", "y"))

    def keys(self):
        return ["x", "y"]

    def values(self):
        return [1, 2.5]

    def __getitem__(self, k):
        return 1 if k == "x" else 2.5


def test_from_julia_dict_wrapper():
    assert from_julia(_FakeDictValue()) == {"x": 1, "y": 2.5}


def test_from_julia_rejects_non_standard():
    class Custom:
        pass

    with pytest.raises(ConversionError):
        from_julia(Custom())
