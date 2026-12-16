"""Mechanical fields plus the optional atom axis."""

from molsysmt.attribute.attributes import attributes as _all_attributes
from molsysmt.native.molecular_mechanics_dict import molecular_mechanics_parameters

_supported = molecular_mechanics_parameters | {
    "atom_index",
    "n_atoms",
    "n_parameter_sets",
    "n_particles",
    "particle_parameters",
}
attributes = {name: name in _supported for name in _all_attributes}
del _all_attributes
