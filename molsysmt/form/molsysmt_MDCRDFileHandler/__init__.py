from .attributes import attributes
from .copy import copy
from .extract import extract
from .get_structural_attributes import (
    get_atom_index_from_atom,
    get_box_from_system,
    get_coordinates_from_atom,
    get_coordinates_from_system,
    get_n_atoms_from_atom,
    get_n_atoms_from_system,
    get_n_structures_from_system,
)
from .has_attribute import has_attribute
from .is_form import is_form
from .iterators import StructuresIterator

form_name = "molsysmt.MDCRDFileHandler"
form_type = "class"
form_info = ["AMBER ASCII coordinate file with explicit atom count and box layout", ""]
piped_topological_attribute = None
piped_structural_attribute = None
piped_any_attribute = None
bonds_are_explicit = False
bonds_can_be_computed = False
_convert_to = {
    form_name: "to_molsysmt_MDCRDFileHandler",
    "molsysmt.Structures": "to_molsysmt_Structures",
}

__all__ = [
    "StructuresIterator",
    "attributes",
    "copy",
    "extract",
    "get_atom_index_from_atom",
    "get_box_from_system",
    "get_coordinates_from_atom",
    "get_coordinates_from_system",
    "get_n_atoms_from_atom",
    "get_n_atoms_from_system",
    "get_n_structures_from_system",
    "has_attribute",
    "is_form",
]
