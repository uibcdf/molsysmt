from molsysmt._private.smonitor import ArgumentError


def digest_potential(potential, caller=None):
    if isinstance(potential, str) and potential in ("cosine", "wrapped_harmonic"):
        return potential
    raise ArgumentError(
        "potential",
        value=potential,
        caller=caller,
        message="Choose 'cosine' or 'wrapped_harmonic' for a dihedral restraint.",
    )
