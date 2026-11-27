from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import flat_axis


def digest_particle_indices(particle_indices, caller=None):
    values = flat_axis(particle_indices, "particle_indices", caller)
    if isinstance(values, str):
        raise ArgumentError("particle_indices", value=values, caller=caller)
    return values
