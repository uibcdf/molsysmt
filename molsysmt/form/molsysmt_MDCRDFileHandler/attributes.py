from molsysmt.attribute.attributes import attributes as _attributes

_FIELDS = {
    "n_atoms",
    "atom_index",
    "n_structures",
    "structure_index",
    "coordinates",
    "box",
}

attributes = {key: key in _FIELDS for key in _attributes}
