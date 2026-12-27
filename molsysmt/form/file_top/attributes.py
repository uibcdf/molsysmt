from molsysmt.attribute.attributes import attributes as _all_attributes

_FIELDS = {
    "atom_index",
    "atom_name",
    "atom_type",
    "group_index",
    "group_id",
    "group_name",
    "group_type",
    "molecule_index",
    "molecule_name",
    "molecule_type",
    "n_groups",
    "n_molecules",
    "n_bonds",
    "bonded_atom_pairs",
    "bond_type",
} | {
    "n_atoms",
    "atom_id",
    "partial_charge",
    "atom_ff_type",
    "bond_index",
    "bonded_atoms",
}

attributes = {name: name in _FIELDS for name in _all_attributes}
