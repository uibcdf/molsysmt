from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import flat_axis


def digest_atom_to_particle(atom_to_particle, caller=None):
    axis = flat_axis(atom_to_particle, "atom_to_particle", caller, minimum=-1)
    if isinstance(axis, str):
        raise ArgumentError("atom_to_particle", value=axis, caller=caller)
    return axis
