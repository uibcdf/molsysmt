"""Validating a GROMACS run-settings path."""

from pathlib import Path

from molsysmt._private.smonitor import ArgumentError


def digest_mdp_filename(mdp_filename, caller=None):
    if (
        isinstance(mdp_filename, (str, Path))
        and Path(mdp_filename).suffix.lower() == ".mdp"
    ):
        return Path(mdp_filename)
    raise ArgumentError("mdp_filename", value=mdp_filename, caller=caller)
