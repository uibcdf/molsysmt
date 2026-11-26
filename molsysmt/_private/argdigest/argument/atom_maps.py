from molsysmt._private.smonitor import ArgumentError


def digest_atom_maps(atom_maps, caller=None):
    if (
        caller
        == "molsysmt.third_party.openmm.build_parameterized_system.build_parameterized_system"
        and isinstance(atom_maps, (list, tuple))
        and not atom_maps
    ):
        return ()
    if (
        isinstance(atom_maps, (list, tuple))
        and atom_maps
        and all(isinstance(item, dict) for item in atom_maps)
    ):
        return atom_maps
    raise ArgumentError("atom_maps", value=atom_maps, caller=caller)
