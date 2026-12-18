from molsysmt._private.smonitor import ArgumentError


def digest_interchange(interchange, caller=None):
    from openff.interchange import Interchange

    if isinstance(interchange, Interchange):
        return interchange
    raise ArgumentError(
        "interchange", caller=caller, message="Supply an OpenFF Interchange."
    )
