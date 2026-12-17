# openalea.multiScaletreegraphpy

[![Actions Status][actions-badge]][actions-link]
[![Documentation Status][rtd-badge]][rtd-link]

[![Conda-Forge][conda-badge]][conda-link]

[![GitHub Discussion][github-discussions-badge]][github-discussions-link]

<!-- SPHINX-START -->

This `Python` package is a wrapper around the `Julia` package `MultiScaleTreeGraph.jl` available [here](https://github.com/VEZY/MultiScaleTreeGraph.jl) (documentation [here](https://vezy.github.io/MultiScaleTreeGraph.jl/stable/))which is a package for reading, writting, analysing and ploting MTG (Multi-scale Tree Graph) files. The package is designed to be used in the context of plant architecture analysis.

In addition, it can also convert openalea `MTG` objects into Julia MultiScaleTreeGraph `Node` using `openalea_to_julia(my_mtg)` and `julia_to_openalea(my_Node)` functions.

> **Note**
>
> This package is still in development and should be used with caution. It is meant to be a proof of concept !

> **Note**
>
> This package is based on the implementation of the `diffeqpy` package available [here](https://github.com/SciML/diffeqpy/tree/master)

## Installation

Build yourself a dedicated `conda` environment. Although it relies on `Julia`, it is not mandatory to have `Julia` installed on your machine. The package will download the `Julia` binaries for you if it can't find it.

```bash
mamba create -n MultiScaleTreeGraphPy python
mamba activate MultiScaleTreeGraphPy
mamba install -c openalea3 openalea.mtg # if you want to convert an openalea MTG to a MultiScaleTreeGraph Node
mamba install -c conda-forge xxx xxx (julia) ... # if you want to install a local version of julia in the environment
git clone https://github.com/openalea/MultiScaleTreeGraphPy.git
cd MultiScaleTreeGraphPy
pip install -e .
```
or directly 

```bash
git clone https://github.com/openalea/MultiScaleTreeGraphPy.git 
cd ArchimedLightPy
mamba env create -f environment.yaml
```


The `Julia` binaries and the `MultiScaleTreeGraph.jl` dependancy are managed with [`juliapkg`](https://github.com/JuliaPy/juliapkg). By default they are downloaded and installed automatically the first time the package is used, which can take a while (download + pre-compilation).

Alternatively, you can install them in advance at package-install time:

- with `conda`/`mamba`, they are installed automatically when the package is installed (a post-link script runs `multiscaletreegraphpy-install`),
- with `pip`, run the `multiscaletreegraphpy-install` command (or `python -m openalea.multiscaletreegraphpy.install`) after installing the package:

```bash
pip install .
multiscaletreegraphpy-install
```

This downloads `Julia` and the `MultiScaleTreeGraph.jl` dependancy into the current project (in the `pyjuliapkg/` folder) so that later imports are fast.

```python
from openalea.multiscaletreegraphpy import jmtg, julia_to_openalea, openalea_to_julia
my_mtg = jmtg.read_mtg("path/to/mtg/file.mtg")
df = jmtg.DataFrame(my_mtg)
df
jmtg.node_attributes(my_mtg)

oa_mtg = julia_to_openalea(my_mtg)
...
```

<!-- prettier-ignore-start -->
[actions-badge]:            https://github.com/openalea/MultiScaleTreeGraphPy/workflows/CI/badge.svg
[actions-link]:             https://github.com/openalea/MultiScaleTreeGraphPy/actions
[conda-badge]:              https://img.shields.io/conda/vn/conda-forge/MultiScaleTreeGraphPy
[conda-link]:               https://github.com/conda-forge/MultiScaleTreeGraphPy-feedstock
[github-discussions-badge]: https://img.shields.io/static/v1?label=Discussions&message=Ask&color=blue&logo=github
[github-discussions-link]:  https://github.com/openalea/MultiScaleTreeGraphPy/discussions
[rtd-badge]:                https://readthedocs.org/projects/MultiScaleTreeGraphPy/badge/?version=latest
[rtd-link]:                 https://MultiScaleTreeGraphPy.readthedocs.io/en/latest/?badge=latest

<!-- prettier-ignore-end -->
