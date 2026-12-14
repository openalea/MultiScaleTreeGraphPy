from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from juliacall import JuliaError

pytest.importorskip("openalea.mtg")

import openalea.mtg as oa_mtg

from openalea.multiscaletreegraphpy import interop, julia_to_openalea, openalea_to_julia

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


def _assert_openalea_equals_julia_parse(g: oa_mtg.MTG, jroot: Any) -> oa_mtg.MTG:
    """Assert that a Julia tree reconstructs OpenAlea's native ``g``."""
    g2 = julia_to_openalea(jroot)
    assert set(g.vertices()) == set(g2.vertices())
    assert set(g2.properties()) <= set(g.properties())
    props = [
        p
        for p in g.properties()
        if p in g2.properties() and p not in ("edge_type", "label", "index")
    ]
    assert _tree_equal(_tree_key(g, props, 0), _tree_key(g2, props, 0))
    return g2


def _assert_roundtrip(g: oa_mtg.MTG) -> oa_mtg.MTG:
    return _assert_openalea_equals_julia_parse(g, openalea_to_julia(g))


def _julia_nodes(root: Any) -> list[Any]:
    ordered: list[Any] = []
    pending = deque([root])
    while pending:
        cur = pending.popleft()
        ordered.append(cur)
        for child in interop.jmtg.children(cur):  # type: ignore[attr-defined]
            pending.append(child)
    ordered.sort(key=interop.jmtg.node_id)  # type: ignore[attr-defined]
    return ordered


def _julia_classes(root: Any) -> list[tuple[str, int]]:
    """Symbol -> scale map, normalized for parser-policy differences.

    Julia renames the implicit scale-0 ``$`` class to ``Scene``, while OpenAlea
    (via ``write_mtg``) writes ``$``; both refer to the same implicit root.
    OpenAlea also drops declared-but-unused classes, so only the classes used by
    the tree body are compared.
    """
    jmtg = interop.jmtg  # type: ignore[attr-defined]
    classes = {str(jmtg.symbol(n)): int(jmtg.scale(n)) for n in _julia_nodes(root)}
    attrs = dict(jmtg.attributes(root, format=interop._DICT_FORMAT))
    for _s, sc in zip(
        attrs[jmtg.seval(":symbols")], attrs[jmtg.seval(":scales")], strict=True
    ):
        if int(sc) == 0:
            classes["Scene"] = 0
    return sorted(classes.items())


def _julia_node_signature(n: Any) -> tuple[Any, ...]:
    jmtg = interop.jmtg  # type: ignore[attr-defined]
    p = jmtg.parent(n)
    return (
        str(jmtg.symbol(n)),
        int(jmtg.index(n)),
        str(jmtg.link(n)),
        int(jmtg.scale(n)),
        int(jmtg.node_id(p)) if p is not None else None,
    )


def _julia_feature_attrs(n: Any) -> dict[str, Any]:
    from openalea.multiscaletreegraphpy.values import from_julia

    out: dict[str, Any] = {}
    for k, v in dict(
        interop.jmtg.attributes(n, format=interop._DICT_FORMAT)  # type: ignore[attr-defined]
    ).items():
        ks = str(k)
        if ks in ("symbols", "scales", "description"):
            continue
        out[ks] = from_julia(v)
    return out


def _assert_julia_trees_equal(a: Any, b: Any) -> None:
    """Compare two Julia trees: classes + tree structure + per-node features."""
    assert _julia_classes(a) == _julia_classes(b)
    na, nb = _julia_nodes(a), _julia_nodes(b)
    assert len(na) == len(nb)
    for x, y in zip(na, nb, strict=False):
        assert _julia_node_signature(x) == _julia_node_signature(y)
        assert _julia_feature_attrs(x) == _julia_feature_attrs(y)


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
    """Header attrs (symbols/scales/description) are not copied onto vertex 0.

    ``julia_to_openalea`` reproduces OpenAlea's native parse, which does not
    carry these header sections as vertex properties.
    """
    jmtg = interop.jmtg  # type: ignore[attr-defined]
    root_attrs: dict[Any, Any] = {
        jmtg.seval(":symbols"): ["Palm", "Stem"],
        jmtg.seval(":scales"): [1, 2],
    }
    ColumnTable = jmtg.seval("MultiScaleTreeGraph.ColumnTable")
    root_attrs["description"] = ColumnTable(
        LEFT=["U", "U"], RIGHT=["U,W,B", "U,W"], RELTYPE=["+", "<"], MAX=["?", "1"]
    )
    node = jmtg.Node(1, jmtg.NodeMTG("/", "Palm", 1, 1), root_attrs)

    g = julia_to_openalea(node)
    assert set(g.vertices()) == {0, 1}
    assert g.label(1) == "Palm1"
    assert g.scale(1) == 1
    assert g.complex(1) == 0
    for k in ("symbols", "scales", "description"):
        assert k not in g.properties()


def test_openalea_to_julia_matches_native_parse():
    """TEST2: openalea_to_julia(MTG(f)) equals Julia's native parse.

    Compares classes, tree structure and per-node features, ignoring the
    DESCRIPTION section's formatting.
    """
    for name in ("mtg1.mtg", "mtg5.mtg"):
        p = _DATA / name
        if not p.exists():
            pytest.skip(f"{name} not found")
        try:
            jroot = interop.jmtg.read_mtg(str(p))  # type: ignore[attr-defined]
        except JuliaError:
            pytest.skip(f"jmtg.read_mtg({name}) unavailable")
        _assert_julia_trees_equal(jroot, openalea_to_julia(oa_mtg.MTG(p)))


def test_julia_native_parse_matches_openalea():
    """TEST1: julia_to_openalea(jmtg.read_mtg(f)) equals OpenAlea's native parse."""
    for name in ("mtg1.mtg", "mtg5.mtg"):
        p = _DATA / name
        if not p.exists():
            pytest.skip(f"{name} not found")
        try:
            jroot = interop.jmtg.read_mtg(str(p))  # type: ignore[attr-defined]
        except JuliaError:
            pytest.skip(f"jmtg.read_mtg({name}) unavailable")
        _assert_openalea_equals_julia_parse(oa_mtg.MTG(p), jroot)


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
