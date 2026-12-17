@echo off
:: Install the Julia dependencies of openalea.multiscaletreegraphpy
::
:: Dependencies are installed into %PREFIX%\julia_env and registered in its
:: pyjuliapkg\juliapkg.json, so importing the Python package afterwards does not
:: trigger any install at load time.

set PYTHON_JULIAPKG_PROJECT=%PREFIX%\julia_env

"%PREFIX%\python.exe" -m openalea.multiscaletreegraphpy.install
