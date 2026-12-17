#!/bin/bash
# Install the Julia dependencies of openalea.multiscaletreegraphpy
#
# Dependencies are installed into $PREFIX/julia_env and registered in its
# pyjuliapkg/juliapkg.json, so importing the Python package afterwards does not
# trigger any install at load time.

set -euo pipefail

export PYTHON_JULIAPKG_PROJECT="$PREFIX/julia_env"

"$PREFIX/bin/python" -m openalea.multiscaletreegraphpy.install
