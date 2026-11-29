# `jmtg` is the Julia MultiScaleTreeGraph module (jmtg.py mutates itself into it at
# runtime), so mypy cannot see its attributes; silence attr-defined for this module.
# mypy: disable-error-code="attr-defined"
from __future__ import annotations

import re
from collections import deque
from typing import Any

from juliacall import JuliaError
from openalea.mtg import MTG

from . import jmtg
from .values import ConversionError, from_julia, to_julia

# OpenAlea properties that are recreated by the conversion rather than transferred.
_INTERNAL_PROPS = ("edge_type", "label", "index")
# Reserved node attribute carrying an OpenAlea vertex's direct complex parent
# through the Julia encoding. A Julia node has a single parent slot, so when a
# vertex has both a tree edge (``+``/``<``) and a complex parent (cross-scale
# component), the complex parent is stored here as a Julia node id.
_COMPLEX_PARENT_ATTR = "_complex_parent"
# MTG-header sections carried on the root node by the Julia package.
# OpenAlea represents them as global attributes on its implicit vertex 0.
_HEADER_ATTRS = ("symbols", "scales", "description")
_DICT_FORMAT = jmtg.seval(":dict")


def _label_to_sym_index(label: str) -> tuple[str, int]:
    """From the label of form e.g. ``Plant1``, returns symbol and index"""
    if not label:
        return "", -9999
    m = re.match(r"^([A-Za-z_]+)([-+]?\d*)$", label)
    if m:
        sym = m.group(1)
        idxs = m.group(2)
        if idxs == "":
            return sym, -9999
        try:
            return sym, int(idxs)
        except ValueError:
            return sym, -9999
    m2 = re.search(r"(\d+)$", label)
    if m2:
        num = m2.group(1)
        sym = label[: -len(num)]
        try:
            return sym, int(num)
        except ValueError:
            return sym, -9999
    return label, -9999


def _mk_label(sym: str, idx: int) -> str:
    """From symbol and index, returns a label, e.g. ``Plant`` & ``1`` -> ``Plant1``"""
    if idx == -9999:
        return sym
    return sym + str(idx)


def julia_to_openalea(node: Any) -> MTG:
    """Convert a Julia MultiScaleTreeGraph.Node to an openalea.mtg.MTG.

    ``+``/``<`` links become tree children (same scale as their parent)
    ``/`` links become components (scale +1)
    The root becomes a component of OpenAlea's implicit vertex 0.
    OpenAlea derives scales from structure, so Julia scales that conflict
    with the links are "normalized".
    MTG-header attributes carried by the Julia root (``symbols``, ``scales``,
    ``description``) are stored on OpenAlea's vertex 0.

    Cross-scale components (a vertex that is both a tree child and the complex
    parent of another vertex) are restored from their reserved
    ``_complex_parent`` attribute.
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

    # Handle attributes per node
    node_attrs: dict[int, dict[str, Any]] = {}
    for n in ordered:
        nid = jmtg.node_id(n)
        attrs = {
            str(k): from_julia(v)
            for k, v in dict(jmtg.attributes(n, format=_DICT_FORMAT)).items()
            if str(k) not in _HEADER_ATTRS
        }
        node_attrs[nid] = attrs

    # Insert nodes in openalea.mtg object
    g = MTG()
    nid_to_vid: dict[int, int] = {}
    for n in ordered:
        # Get id, parent, link, label of the node
        nid = jmtg.node_id(n)
        if jmtg.scale(n) == 0:
            nid_to_vid[nid] = 0
            continue
        parent = jmtg.parent(n)
        link = str(jmtg.link(n))
        label = _mk_label(str(jmtg.symbol(n)), jmtg.index(n))
        parent_vid = nid_to_vid.get(
            jmtg.node_id(parent) if parent is not None else 0, 0
        )
        # The Julia tree keeps the tree edge of a cross-scale component (e.g. a
        # ``+`` E1 whose complex parent is the B9 vertex above it);
        # the complex parent is carried as a reserved attribute.
        # Re-register the component relationship, then re-attach the tree edge if there is one.
        complex_parent_id = node_attrs[nid].pop(_COMPLEX_PARENT_ATTR, None)
        if complex_parent_id is not None:
            cv = g.add_component(nid_to_vid[complex_parent_id], label=label)
            if parent is not None and link in ("+", "<"):
                g.add_child(parent_vid, child=cv, edge_type=link)
        elif link in ("+", "<"):
            cv = g.add_child(parent_vid, label=label)
        else:
            cv = g.add_component(parent_vid, label=label)
        nid_to_vid[nid] = cv

        # Add properties of the node
        g.property("edge_type")[cv] = link if link in ("+", "<", "/") else "/"
        g.property("index")[cv] = jmtg.index(n)
        for k, val in node_attrs[nid].items():
            if k not in g.properties():
                g.add_property(k)
            g.property(k)[cv] = val

    # Move the MTG-header attributes of the Julia root onto OpenAlea's vertex 0.
    # Skip values that cannot be converted to Python
    # (e.g. the DESCRIPTION section stored as a Julia ``ColumnTable``).
    header: dict[str, Any] = {}
    for k, v in dict(jmtg.attributes(root, format=_DICT_FORMAT)).items():
        if str(k) not in _HEADER_ATTRS:
            continue
        try:
            header[str(k)] = from_julia(v)
        except (JuliaError, ConversionError):
            # Should we really do that ?
            continue
    for k, val in header.items():
        if val is not None:
            g.add_property(k)
            g.property(k)[0] = val

    return g


def openalea_to_julia(g: MTG) -> Any:
    """Convert an openalea.mtg.MTG to a Julia MultiScaleTreeGraph.Node (root).

    ``+``/``<`` tree edges and ``/`` component edges map onto the corresponding Julia links.
    Global MTG-header attributes stored on OpenAlea's vertex 0 (``symbols``,
    ``scales``, ``description``) are restored on the Julia root node.

    When a vertex is both a tree child and a cross-scale component, its tree
    edge is kept in the Julia tree and its direct complex parent is stored as a
    reserved ``_complex_parent`` attribute (the complex parent's Julia node id).
    """
    # Get list of vertices
    vertices = sorted(g.vertices())
    # Get list of properties
    props = [
        p for p in g.properties() if p not in _INTERNAL_PROPS and p not in _HEADER_ATTRS
    ]
    # Global attributes stored on OpenAlea's implicit vertex 0.
    header_attrs = {
        pk: to_julia(g.property(pk).get(0))
        for pk in _HEADER_ATTRS
        if pk in g.properties() and g.property(pk).get(0) is not None
    }
    # Mapping of vertices to nodes
    vid_to_node: dict[int, Any] = {}
    julia_root_vid: int | None = None

    # Go through the mtg graph
    for vid in vertices:
        if g.scale(vid) == 0:
            continue
        label = g.label(vid)
        sym, idx = _label_to_sym_index(label)
        cls_name = g.class_name(vid) if hasattr(g, "class_name") else sym
        # Does this make sense ?
        if not sym:
            sym = cls_name or str(label)
        # Get parent, scale, link
        parent_v = g.parent(vid)
        scale_v = g.scale(vid)
        edge_type_v = g.edge_type(vid) if parent_v is not None else "/"
        # Resolve different parent cases
        # Case 1: Same scale and "+"/"<" relation
        if parent_v is not None:
            julia_parent_vid = parent_v
        # Case 2: component case
        else:
            complex_v = g.complex(vid)
            # link "/" case
            if complex_v not in (None, 0):
                julia_parent_vid = complex_v
                edge_type_v = "/"
            # root case
            else:
                julia_parent_vid = None
                # Probably useless
                edge_type_v = (
                    g.edge_type(vid) if g.edge_type(vid) in ("+", "<", "/") else "/"
                )

        # Now handle attributes
        attrs: dict[str, Any] = {}
        for pk in props:
            val = g.property(pk).get(vid)
            if val is not None:
                attrs[pk] = to_julia(val)

        # Vertex's complex parent is stored as an attribute
        # so ``julia_to_openalea`` can restore the component structure.
        complex_vid = g._complex.get(vid) if hasattr(g, "_complex") else None
        if complex_vid not in (None, 0) and complex_vid in vid_to_node:
            attrs[_COMPLEX_PARENT_ATTR] = jmtg.node_id(vid_to_node[complex_vid])

        # Create the Node
        node_v = jmtg.NodeMTG(edge_type_v, sym, idx, scale_v)
        if julia_parent_vid is None:
            julia_root_vid = vid
            node = jmtg.Node(len(vid_to_node) + 1, node_v, {**attrs, **header_attrs})
        else:
            node_p = vid_to_node.get(julia_parent_vid)
            if node_p is None:
                node = jmtg.Node(len(vid_to_node) + 1, node_v, attrs)
            else:
                node = jmtg.Node(len(vid_to_node) + 1, node_p, node_v, attrs)
        vid_to_node[vid] = node

    # Handle root node case... not sure about all these cases
    if julia_root_vid is not None:
        root_node = vid_to_node.get(julia_root_vid)
    elif vid_to_node:
        root_node = next(iter(vid_to_node.values()))
    else:
        root_node = None
    if root_node is not None:
        return root_node
    return jmtg.Node(jmtg.NodeMTG("/", "MTG", 1, 1))
