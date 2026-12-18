from molsysmt.attribute.attributes import attributes as _all_attributes

attributes = {ii: False for ii in _all_attributes}

attributes["atom_index"] = True
attributes["atom_id"] = True
attributes["atom_name"] = True
attributes["atom_type"] = True
attributes["group_index"] = True
attributes["group_id"] = True
attributes["group_name"] = True
attributes["group_type"] = True
attributes["partial_charge"] = True
attributes["atom_ff_type"] = True
attributes["n_atoms"] = True
attributes["n_bonds"] = True
attributes["bonded_atom_pairs"] = True
attributes["bond_type"] = True
attributes["bond_evidence"] = True
attributes["connectivity_completeness"] = True
attributes["box"] = True

del _all_attributes
