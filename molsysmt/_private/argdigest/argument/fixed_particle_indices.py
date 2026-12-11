from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import flat_axis


def digest_fixed_particle_indices(fixed_particle_indices, caller=None):
    indices = flat_axis(fixed_particle_indices, "fixed_particle_indices", caller)
    if indices is None or isinstance(indices, str):
        raise ArgumentError("fixed_particle_indices", value=indices, caller=caller)
    return indices
