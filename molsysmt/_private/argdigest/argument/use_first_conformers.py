from molsysmt._private.smonitor import ArgumentError


def digest_use_first_conformers(use_first_conformers, caller=None):
    if type(use_first_conformers) is bool:
        return use_first_conformers
    raise ArgumentError(
        "use_first_conformers", value=use_first_conformers, caller=caller
    )
