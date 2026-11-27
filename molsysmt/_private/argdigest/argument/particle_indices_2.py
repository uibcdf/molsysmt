from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import flat_axis


def digest_particle_indices_2(particle_indices_2, caller=None):
    values = flat_axis(particle_indices_2, "particle_indices_2", caller)
    if isinstance(values, str):
        raise ArgumentError("particle_indices_2", value=values, caller=caller)
    return values
