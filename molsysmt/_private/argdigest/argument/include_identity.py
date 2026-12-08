from molsysmt._private.smonitor import ArgumentError


def digest_include_identity(include_identity, caller=None):
    if isinstance(include_identity, bool):
        return include_identity
    raise ArgumentError("include_identity", value=include_identity, caller=caller)
