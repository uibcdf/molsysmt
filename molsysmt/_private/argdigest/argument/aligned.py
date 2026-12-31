from molsysmt._private.smonitor import ArgumentError


def digest_aligned(aligned, caller=None):
    if isinstance(aligned, bool):
        return aligned
    raise ArgumentError("aligned", value=aligned, caller=caller)
