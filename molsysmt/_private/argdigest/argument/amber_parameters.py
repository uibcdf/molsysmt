from pathlib import Path

from molsysmt._private.smonitor import ArgumentError


def digest_amber_parameters(amber_parameters, caller=None):
    from parmed.amber import AmberParm

    if type(amber_parameters) is AmberParm:
        return amber_parameters
    if isinstance(amber_parameters, (str, Path)) and amber_parameters:
        return Path(amber_parameters)
    raise ArgumentError(
        "amber_parameters",
        caller=caller,
        message="Supply a local prmtop path or a ParmEd AmberParm.",
    )
