from molsysmt.attribute import attributes as _all_attributes
from molsysmt.form._smiles import GRAPH_FIELDS

attributes = {ii: False for ii in _all_attributes.keys()}

# string:smiles exposes the same topological attributes as rdkit.Mol
# (chemical attributes are read through molsysmt.MolSys)
for ii, jj in _all_attributes.items():
    if jj["topological"]:
        attributes[ii] = True

attributes["formal_charge"] = True
attributes["partial_charge"] = False
for ii in GRAPH_FIELDS:
    attributes[ii] = True

del _all_attributes
