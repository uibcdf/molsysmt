from molsysmt._private.smonitor import ArgumentError

from .scale import digest_scale


def digest_electrostatics(electrostatics, caller=None):
    try:
        value = digest_scale(electrostatics, caller=caller)
    except ArgumentError as error:
        raise ArgumentError("electrostatics", caller=caller) from error
    if value > 1:
        raise ArgumentError("electrostatics", caller=caller)
    return value
