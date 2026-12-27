from molsysmt.attribute.attributes import attributes as _all_attributes

_FIELDS = {
    "atom_index",
    "atom_id",
    "atom_name",
    "atom_type",
    "n_atoms",
    "group_index",
    "group_id",
    "group_name",
    "group_type",
    "n_groups",
    "chain_index",
    "chain_id",
    "chain_name",
    "n_chains",
    "structure_index",
    "structure_id",
    "n_structures",
    "coordinates",
    "occupancy",
    "b_factor",
}
attributes = {name: name in _FIELDS for name in _all_attributes}
