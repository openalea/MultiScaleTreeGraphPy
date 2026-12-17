from __future__ import annotations

import argparse
import json
import sys
from importlib import resources

import juliapkg

_DEP_FILE = "juliapkg.json"


def install_julia_deps() -> None:
    """Install julia and the Julia packages declared in the ``juliapkg.json`` file.

    Registers the dependencies in the current juliapkg project (the file that
    ``juliacall`` looks up first at load time), so loading the package afterwards does
    not trigger any install. It must be run once per environment, e.g. from the conda
    ``post-link`` script or the ``multiscaletreegraphpy-install`` console script.
    """

    deps = json.loads(
        (resources.files(__package__) / _DEP_FILE).read_text(encoding="utf-8")
    )

    # First install Julia (if needed)
    if julia := deps.get("julia"):
        juliapkg.require_julia(julia)

    # Then install dependencies Julia dependencies (if any)
    for name, spec in deps.get("packages", {}).items():
        juliapkg.add(name, uuid=spec.get("uuid"))

    juliapkg.resolve()


# Entrypoint for install in pyproject.toml
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="multiscaletreegraphpy-install",
        description="Install julia and the Julia dependencies of "
        "openalea.multiscaletreegraphpy.",
    )
    parser.parse_args(argv)
    install_julia_deps()
    print(f"Julia dependencies installed in project: {juliapkg.project()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
