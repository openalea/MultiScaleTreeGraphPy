# `jmtg` is the Julia MultiScaleTreeGraph module (jmtg.py mutates itself into it at
# runtime), so mypy cannot see its attributes; silence attr-defined for this module.
# mypy: disable-error-code="attr-defined"
from __future__ import annotations

import re
from typing import Any

from juliacall import JuliaError
from openalea.mtg import MTG, traversal
from openalea.mtg.io import get_label, get_name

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


def julia_to_openalea(node: Any) -> MTG:
    """Convert a Julia MultiScaleTreeGraph.Node to an openalea.mtg.MTG.

    The Julia tree keeps links that OpenAlea forbids (cross-scale ``+``/``<``):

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

    # Insert nodes in openalea.mtg object.
    g = MTG()
    stack: list[tuple[Any, tuple[tuple[Any, int], ...]]] = [(root, ())]
    while stack:
        n, ancestors = stack.pop()
        # Get the scale
        scale = jmtg.scale(n)
        # Get the label of the node
        label = _mk_label(str(jmtg.symbol(n)), jmtg.index(n))
        # Get the complex and tree of the node
        complex_vid: int | None = None
        tree_vid: int | None = None
        for a, av in reversed(ancestors):
            a_scale = jmtg.scale(a)
            if complex_vid is None and a_scale == scale - 1:
                complex_vid = av
            if tree_vid is None and a_scale == scale:
                tree_vid = av
            if complex_vid is not None and tree_vid is not None:
                break
        link = str(jmtg.link(n))
        # Case the parent is at same scale
        if link in ("+", "<"):
            edge = link
        # Case the parent is not at same scale, not root
        elif tree_vid is not None:
            p = jmtg.parent(n)
            edge = str(jmtg.link(p)) if p is not None else "+"
            if edge not in ("+", "<"):
                edge = "+"
        # Case root
        else:
            edge = ""

        # Case root
        cv = g.add_component(0 if complex_vid is None else complex_vid, label=label)
        # Add child
        if tree_vid is not None:
            g.add_child(tree_vid, child=cv, edge_type=edge)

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
            # Skip missing values (``nothing``/``missing``):
            # Julia stores node attributes so every node reports every
            # column, with ``nothing`` for unset cells.
            # OpenAlea represents an empty cell by an absent property key,
            # so a ``None`` value must not create one
            if pyval is None:
                continue
            if ks not in g.properties():
                g.add_property(ks)
            g.property(ks)[cv] = pyval

        for child in reversed(jmtg.children(n)):
            stack.append((child, (*ancestors, (n, cv))))

    return g


def openalea_to_julia(g: MTG) -> Any:
    """Convert an openalea.mtg.MTG to a Julia MultiScaleTreeGraph.Node (root)."""
    # Retrieve labels
    label = g.property("label")
    # Set Julia Node-0 attributes
    class_at_scale = {get_name(lab): g.scale(id) for id, lab in label.items()}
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

    # Reconstruct graph. Use the "column" to define the type of relation.
    edge_type = g.property("edge_type")
    column: dict[int, int] = {}  # indicator to help distinct parent and complex
    last_at: dict[int, Any] = {}  # indicator to help distinct parent and complex
    root_node: Any | None = None
    node_id = 1
    prev: int | None = None  # Previous vertex in the traversal
    for v in traversal.iter_mtg2(g, g.root):
        # Root: don't do anything yet
        if v == 0:
            continue
        # First node
        if prev is None:
            link = "/"
            col = 0
            parent_node = None
        # Case previous vertex is the complex
        elif g.complex(v) == prev:
            link = "/"
            col = column[prev]
            parent_node = last_at[col]
        # Case previous vertex is not the complex
        else:
            parent = g.parent(v)
            pc = column[parent]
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
            parent_node = last_at[pc]
        column[v] = col
        name = get_label(label.get(v) or str(v))
        m = _MTG_LINE_RE.match(name)
        symbol, index = (m.group(1), int(m.group(2))) if m else (name, -9999)
        # Create node from link, symbol and index
        node_mtg = jmtg.NodeMTG(link, symbol, index, g.scale(v))
        # Handle attributes
        pyattr: dict[Any, Any] = {}
        for pk in props:
            val = g.property(pk).get(v)
            if val is not None:
                pyattr[pk] = to_julia(val)
        # Case root
        if parent_node is None:
            node = jmtg.Node(node_id, node_mtg, {**pyattr, **header_attrs})
        # Every other Node
        else:
            node = jmtg.Node(node_id, parent_node, node_mtg, pyattr)
        last_at[col] = node
        if root_node is None:
            root_node = node
        prev = v
        node_id += 1

    return root_node
