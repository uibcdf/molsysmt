from molsysmt._private.smonitor import ArgumentError

from .scale import digest_scale


def digest_sterics(sterics, caller=None):
    try:
        value = digest_scale(sterics, caller=caller)
    except ArgumentError as error:
        raise ArgumentError("sterics", caller=caller) from error
    if value > 1:
        raise ArgumentError("sterics", caller=caller)
    return value
