# `jmtg` is the Julia MultiScaleTreeGraph module (jmtg.py mutates itself into it at
# runtime), so mypy cannot see its attributes; silence attr-defined for this module.
# mypy: disable-error-code="attr-defined"
from __future__ import annotations

import re
from collections import deque
from typing import Any

from juliacall import JuliaError
from openalea.mtg import MTG, traversal
from openalea.mtg import io as oa_io

from . import jmtg
from .values import ConversionError, from_julia, to_julia

# OpenAlea properties that are recreated by the conversion rather than transferred.
_INTERNAL_PROPS = ("edge_type", "label", "index")
# The ``_line`` property records the original file's line and has no equivalent
# in Julia's parse, so it must not be carried through the round trip.
_SKIP_PROPS = ("_line",)
# MTG-header sections carried on the root node by the Julia package.
# OpenAlea represents them as global attributes on its implicit vertex 0.
_HEADER_ATTRS = ("symbols", "scales", "description")
_DICT_FORMAT = jmtg.seval(":dict")

_MTG_LINE_RE = re.compile(r"^([A-Za-z_]+?)([0-9]+)$")


def _mk_label(sym: str, idx: int) -> str:
    """From symbol and index, returns a label, e.g. ``Plant`` & ``1`` -> ``Plant1``"""
    if idx == -9999:
        return sym
    return sym + str(idx)


# --------------------------------------------------------------------------- #
# Column rule reproduced from Julia's MTG parser (MultiScaleTreeGraph's
# ``read_MTG/parse_mtg.jl``) directly over the OpenAlea graph structure.
# --------------------------------------------------------------------------- #


def _column_rule(g: MTG) -> list[dict[str, Any]]:
    """Return, for each vertex of ``g``, its Julia ``link`` , parent & vertex.

    OpenAlea stores cross-scale links as complex.
    Julia's parser recovers cross-scale ``+``/``<`` links from the column a node occupies in the text layout.
    The parent of a ``+``/``<`` node is the last vertex placed on its parent's column.
    Scale-0 root vertex is skipped.
    """
    edge_type = g.property("edge_type")
    column: dict[int, int] = {}
    last_at: dict[int, int] = {}
    out: list[dict[str, Any]] = []
    prev: int | None = None
    for v in traversal.iter_mtg2(g, g.root):
        if v == 0:
            continue
        if g.scale(v) > 4:
            continue
        if prev is None:
            link = "/"
            col = 0
            parent = None
        elif g.complex(v) == prev:
            link = "/"
            col = column[prev]
            parent = last_at[col]
        else:
            par = g.parent(v)
            pc = column[par]
            e = edge_type.get(v)
            if e == "<":
                link = "<"
                col = pc
            elif e == "+":
                link = "+"
                col = pc + 1
            else:
                link = "/"
                col = pc + 1
            parent = last_at[pc]
        column[v] = col
        last_at[col] = v
        out.append({"link": link, "parent": parent, "vertex": v})
        prev = v
    return out


# --------------------------------------------------------------------------- #


def julia_to_openalea(node: Any) -> MTG:
    """Convert a Julia MultiScaleTreeGraph.Node to an openalea.mtg.MTG.

    The Julia tree keeps links that OpenAlea forbids (cross-scale ``+``/``<``),
    so each Julia node is mapped back onto OpenAlea's native structure:

    - the ``complex`` parent of a vertex is its closest ancestor (in the Julia
      tree) at scale ``s - 1``;
    - the tree parent is its closest ancestor at scale ``s`` (``None`` for a
      pure component);
    - the edge is the link when it is ``+``/``<``; for a ``/`` link the edge is
      recovered from the parent's link.

    MTG-header attributes carried by the Julia root (``symbols``, ``scales``,
    ``description``) are not copied to OpenAlea's vertex 0.
    """
    root = jmtg.get_root(node)

    # Get ordered list of nodes... probably not efficient
    ordered: list[Any] = []
    pending = deque([root])
    while pending:
        cur = pending.popleft()
        ordered.append(cur)
        for child in jmtg.children(cur):
            pending.append(child)
    ordered.sort(key=jmtg.node_id)

    # Complex chain. Dict of node_id -> list of nodes traversed from root to node_id
    complex_chain: dict[int, list[Any]] = {}

    def chain(n: Any) -> list[Any]:
        nid = jmtg.node_id(n)
        if nid in complex_chain:
            return complex_chain[nid]
        c = [n]
        p = jmtg.parent(n)
        if p is not None:
            c += chain(p)
        complex_chain[nid] = c
        return c

    # Insert nodes in openalea.mtg object
    g = MTG()
    nid_to_vid: dict[int, int] = {}
    for n in ordered:
        # Get the id and scale
        nid = jmtg.node_id(n)
        scale = jmtg.scale(n)
        # Get the label and ancestors of the node
        label = _mk_label(str(jmtg.symbol(n)), jmtg.index(n))
        ancestors = chain(n)[1:]
        # Get the complex of the node
        complex_n = next((a for a in ancestors if jmtg.scale(a) == scale - 1), None)
        # Get the tree of the node
        tree_n = next((a for a in ancestors if jmtg.scale(a) == scale), None)
        link = str(jmtg.link(n))
        # Case the parent is at same scale
        if link in ("+", "<"):
            edge = link
        # Case the parent is not at same scale, not root
        elif tree_n is not None:
            p = jmtg.parent(n)
            edge = str(jmtg.link(p)) if p is not None else "+"
            if edge not in ("+", "<"):
                edge = "+"
        # Case root
        else:
            edge = ""

        # Get complex vid
        complex_vid = (
            nid_to_vid[jmtg.node_id(complex_n)] if complex_n is not None else 0
        )
        cv = g.add_component(complex_vid, label=label)
        if tree_n is not None:
            g.add_child(nid_to_vid[jmtg.node_id(tree_n)], child=cv, edge_type=edge)
        nid_to_vid[nid] = cv

        # Add properties of the node
        if edge in ("+", "<"):
            g.property("edge_type")[cv] = edge
        g.property("index")[cv] = jmtg.index(n)
        for k, val in dict(jmtg.attributes(n, format=_DICT_FORMAT)).items():
            ks = str(k)
            if ks in _HEADER_ATTRS:
                continue
            try:
                pyval = from_julia(val)
            except (JuliaError, ConversionError):
                continue
            if ks not in g.properties():
                g.add_property(ks)
            g.property(ks)[cv] = pyval

    return g


def openalea_to_julia(g: MTG) -> Any:
    """Convert an openalea.mtg.MTG to a Julia MultiScaleTreeGraph.Node (root).

    The Julia tree is built directly from the OpenAlea graph structure using
    the same column rule as Julia's ``read_mtg`` (see :func:`_column_rule`),
    so the returned tree matches Julia's native parse (including cross-scale
    ``+``/``<`` links that OpenAlea represents as separate components) without
    any text round trip.
    """
    # Retrieve labels
    label = g.property("label")
    # Set node-0 attributes
    class_at_scale = {oa_io.get_name(lab): g.scale(id) for id, lab in label.items()}
    scales: dict[int, list[str]] = {}
    for class_, scale in class_at_scale.items():
        scales.setdefault(scale, []).append(class_)
    header_symbols: list[str] = ["$"]
    header_scales: list[int] = [0]
    for scale, classes in scales.items():
        for class_ in classes:
            header_symbols.append(class_)
            header_scales.append(scale)
    header_attrs: dict[Any, Any] = {
        jmtg.seval(":symbols"): header_symbols,
        jmtg.seval(":scales"): header_scales,
    }

    # Get list of properties
    props = [
        pk
        for pk in g.properties()
        if pk not in _INTERNAL_PROPS
        and pk not in _HEADER_ATTRS
        and pk not in _SKIP_PROPS
    ]

    created: dict[int, Any] = {}
    node_to_id: dict[int, int] = {}
    node_id = 1
    for nd in _column_rule(g):
        v = nd["vertex"]
        name = oa_io.get_label(label.get(v) or str(v))
        m = _MTG_LINE_RE.match(name)
        symbol, index = (m.group(1), int(m.group(2))) if m else (name, -9999)
        # Create node from link, symbol and index
        node_mtg = jmtg.NodeMTG(nd["link"], symbol, index, g.scale(v))
        # Handle attributes
        pyattr: dict[Any, Any] = {}
        for pk in props:
            val = g.property(pk).get(v)
            if val is not None:
                pyattr[pk] = to_julia(val)
        # Case root
        if nd["parent"] is None:
            created[node_id] = jmtg.Node(node_id, node_mtg, {**pyattr, **header_attrs})
        # Every other Node
        else:
            created[node_id] = jmtg.Node(
                node_id, created[node_to_id[nd["parent"]]], node_mtg, pyattr
            )
        node_to_id[v] = node_id
        node_id += 1
    return created[1]
