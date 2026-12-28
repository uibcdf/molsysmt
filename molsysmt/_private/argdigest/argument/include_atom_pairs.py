from molsysmt._private.smonitor import ArgumentError


def digest_include_atom_pairs(include_atom_pairs, caller=None):
    if isinstance(include_atom_pairs, bool):
        return include_atom_pairs
    raise ArgumentError("include_atom_pairs", value=include_atom_pairs, caller=caller)
