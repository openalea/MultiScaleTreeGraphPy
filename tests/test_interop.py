from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

pytest.importorskip("openalea.mtg")

import openalea.mtg as oa_mtg

from openalea.multiscaletreegraphpy import julia_to_openalea, openalea_to_julia

_DATA = Path(oa_mtg.__file__).parent / "data"


def _equal(a: Any, b: Any) -> bool:
    if hasattr(a, "shape") and hasattr(b, "shape"):
        return bool(np.allclose(np.asarray(a), np.asarray(b), equal_nan=True))
    return bool(a == b)


def _tree_key(g: oa_mtg.MTG, props: list[str], vid: int) -> tuple[Any, ...]:
    children = tuple(sorted(_tree_key(g, props, c) for c in g.children(vid)))
    pvals = tuple((pk, g.property(pk).get(vid)) for pk in props)
    return (g.label(vid), g.scale(vid), pvals, children)


def _tree_equal(a: Any, b: Any) -> bool:
    if isinstance(a, tuple):
        return len(a) == len(b) and all(
            _tree_equal(x, y) for x, y in zip(a, b, strict=False)
        )
    return _equal(a, b)


def _assert_roundtrip(g: oa_mtg.MTG) -> oa_mtg.MTG:
    g2 = julia_to_openalea(openalea_to_julia(g))
    assert set(g.vertices()) == set(g2.vertices())
    assert set(g2.properties()) <= set(g.properties())
    props = [
        p
        for p in g.properties()
        if p in g2.properties() and p not in ("edge_type", "label", "index")
    ]
    assert _tree_equal(_tree_key(g, props, 0), _tree_key(g2, props, 0))
    return g2


def test_mtg1_roundtrip():
    p = _DATA / "mtg1.mtg"
    if not p.exists():
        pytest.skip("mtg1.mtg not found")
    _assert_roundtrip(oa_mtg.MTG(p))


def test_mtg5_roundtrip():
    p = _DATA / "mtg5.mtg"
    if not p.exists():
        pytest.skip("mtg5.mtg not found")
    _assert_roundtrip(oa_mtg.MTG(p))


def test_braeburn_roundtrip():
    """Cross-scale components survive the round trip: write_mtg is byte-identical."""
    from openalea.mtg import io

    p = _DATA / "braeburn.mtg"
    if not p.exists():
        pytest.skip("braeburn.mtg not found")
    g = oa_mtg.MTG(p)
    g2 = _assert_roundtrip(g)
    props = []
    for pp in g.properties():
        if pp in g2.properties() and pp not in ("edge_type", "label", "index"):
            first = next(
                (v for v in g.property(pp).values() if v is not None), None
            )
            props.append((pp, _prop_type(first)))
    assert io.write_mtg(g, properties=props) == io.write_mtg(g2, properties=props)


def _prop_type(val: Any) -> str:
    if isinstance(val, bool):
        return "INT"
    if isinstance(val, int):
        return "INT"
    if isinstance(val, float):
        return "REAL"
    return "STRING"


def test_unconvertible_header_attrs_are_skipped():
    """Header attrs that cannot convert to Python (e.g. DESCRIPTION ColumnTable) are skipped."""
    from openalea.multiscaletreegraphpy import interop

    jmtg = interop.jmtg  # type: ignore[attr-defined]
    root_attrs: dict[Any, Any] = {
        jmtg.seval(":symbols"): ["Palm", "Stem"],
        jmtg.seval(":scales"): [1, 2],
    }
    symbols = [str(s) for s in root_attrs[jmtg.seval(":symbols")]]
    scales = [int(s) for s in root_attrs[jmtg.seval(":scales")]]
    ColumnTable = jmtg.seval("MultiScaleTreeGraph.ColumnTable")
    root_attrs["description"] = ColumnTable(
        LEFT=["U", "U"], RIGHT=["U,W,B", "U,W"], RELTYPE=["+", "<"], MAX=["?", "1"]
    )
    node = jmtg.Node(1, jmtg.NodeMTG("/", "Palm", 1, 1), root_attrs)

    g = julia_to_openalea(node)
    assert sorted(map(str, g.property("symbols").get(0))) == sorted(symbols)
    assert sorted(g.property("scales").get(0)) == sorted(scales)
    assert "description" not in g.properties()


def test_numpy_int_float_stored_as_native_julia_scalars():
    """numpy int/float must reach Julia as native Int64/Float64 (juliacall handles them)."""
    from juliacall import Main as jl

    from openalea.multiscaletreegraphpy import interop

    g = oa_mtg.MTG()
    root = g.add_component(0, label="R")
    g.add_child(root, label="C1")
    for v in sorted(g.vertices()):
        if v:
            g.property("edge_type")[v] = "+"
    g.add_property("diam")
    g.add_property("count")
    for v in sorted(g.vertices()):
        if v:
            g.property("diam")[v] = np.float64(2.5 * v)
            g.property("count")[v] = np.int64(v)

    attrs = {
        str(k).lstrip(":"): v
        for k, v in dict(
            interop.jmtg.attributes(  # type: ignore[attr-defined]
                openalea_to_julia(g), format=interop._DICT_FORMAT
            )
        ).items()
    }
    assert str(jl.typeof(attrs["diam"])) == "Float64"
    assert str(jl.typeof(attrs["count"])) == "Int64"
