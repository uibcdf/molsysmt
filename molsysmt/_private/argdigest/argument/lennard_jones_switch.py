from molsysmt._private.smonitor import ArgumentError


def digest_lennard_jones_switch(lennard_jones_switch, caller=None):
    if lennard_jones_switch is None or (
        isinstance(lennard_jones_switch, str) and lennard_jones_switch == "charmm_force"
    ):
        return lennard_jones_switch
    raise ArgumentError(
        "lennard_jones_switch",
        value=lennard_jones_switch,
        caller=caller,
        message="Use 'charmm_force' for CHARMM force switching or None to keep the template settings.",
    )
