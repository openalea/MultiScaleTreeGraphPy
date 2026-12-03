from __future__ import annotations

from importlib.resources import as_file, files
from pathlib import Path

from juliacall import Main as jl
from openalea.mtg import MTG
from openalea.mtg.io import write_mtg

from openalea.multiscaletreegraphpy import jmtg, julia_to_openalea, openalea_to_julia

# For various reasons, test plants from MultiScaleTreeGraph.jl fail:
# - Explicit declaration of node 0 in the graph
# - Different name of node0 (e.g. $ vs Scene0)
# - Branching from parent scale
# Test plant from MultiScaleTreeGraph.jl
repo_root_jl = jl.seval('normpath(joinpath(dirname(pathof(MultiScaleTreeGraph)),".."))')
simple_plant_file = Path(repo_root_jl).joinpath(
    "test", "files", "simple_plant-blanks.mtg"
)  # simple_plant.mtg

with Path.open(simple_plant_file, "r") as f:
    simple_plant = f.read()
print(simple_plant)

simple_plant_julia = jmtg.read_mtg(str(simple_plant_file))
print(simple_plant_julia)

simple_plant_oa = MTG(simple_plant_file)
properties = [
    (p, "REAL")
    for p in simple_plant_oa.property_names()
    if p not in ["edge_type", "index", "label"]
]
print(write_mtg(simple_plant_oa, properties))


# Try with a test plant from openalea.
# Test plant from openalea.mtg
repo_root_oa = files("openalea.mtg.data")
with as_file(repo_root_oa / "braeburn.mtg") as f:  # agraf.mtg / mtg5.mtg
    plant = f.read_text()
    plant_julia = jmtg.read_mtg(str(f))
    plant_oa = MTG(f)

print(plant)
properties = [
    (p, "REAL")
    for p in plant_oa.property_names()
    if p not in ["edge_type", "index", "label"]
]
print(write_mtg(plant_oa, properties))
print(write_mtg(julia_to_openalea(plant_julia)))
print(openalea_to_julia(plant_oa))


# Test the rewrite capacity
rewritten_plant = "plant_rewritten.mtg"
jmtg.write_mtg(rewritten_plant, simple_plant_julia)
with Path.open(rewritten_plant, "r") as f:
    simple_plant_rewritten = f.read()
print(simple_plant_rewritten)

simple_plant_rewrittent_oa = MTG(rewritten_plant)
