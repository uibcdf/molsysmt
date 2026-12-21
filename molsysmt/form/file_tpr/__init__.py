from ._adapter import (
    attributes,
    copy,
    get_n_atoms_from_system,
    get_n_structures_from_system,
    has_attribute,
    is_form,
)

form_name = "file:tpr"
form_type = "file"
form_info = ["GROMACS compiled run input with a native structural projection", ""]
piped_topological_attribute = "molsysmt.MolSys"
piped_structural_attribute = "molsysmt.Structures"
piped_any_attribute = "molsysmt.MolSys"
bonds_are_explicit = True
bonds_can_be_computed = False
_convert_to = {
    "file:tpr": "to_file_tpr",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Structures": "to_molsysmt_Structures",
    "molsysmt.Topology": "to_molsysmt_Topology",
}
_conversion_opt_kwargs = {"file:tpr": ["output_filename"]}

__all__ = [
    "attributes",
    "copy",
    "get_n_atoms_from_system",
    "get_n_structures_from_system",
    "has_attribute",
    "is_form",
]
