from molsysmt.attribute import attributes as _all_attributes

attributes = {ii: False for ii in _all_attributes.keys()}

for ii, jj in _all_attributes.items():
    if jj["topological"]:
        attributes[ii] = True

attributes["isotope"] = False
for field in (
    "formal_charge",
    "partial_charge",
    "atom_is_aromatic",
    "atom_stereochemistry",
    "bond_id",
    "fractional_bond_order",
    "bond_is_aromatic",
    "bond_joins_components",
    "bond_evidence",
    "coordinates",
    "n_structures",
    "structure_index",
    "box",
    "box_angles",
    "box_lengths",
    "box_volume",
    "box_shape",
):
    attributes[field] = True

del _all_attributes
