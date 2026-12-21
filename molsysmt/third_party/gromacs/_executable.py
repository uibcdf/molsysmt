"""Resolve the optional GROMACS executable used by CLI adapters."""

from pathlib import Path
from shutil import which

from depdigest import dep_digest


@dep_digest("gromacs.cli", when={"executable": "gmx"})
def resolve_executable(executable):
    launcher = which(executable)
    if launcher is None:
        raise FileNotFoundError(f"GROMACS executable not found: {executable}")
    return Path(launcher).absolute()
