from functools import partial

from molsysmt.form._mdtraj_trajectory import project_indexed_trajectory
from molsysmt.native.trr_file_handler import TrrFileHandler

from ._adapter import (
    attributes,
    copy,
    extract,
    get_n_atoms_from_system,
    get_n_structures_from_system,
    has_attribute,
    is_form,
)
from .iterators import StructuresIterator

form_name = "file:trr"
form_type = "file"
form_info = ["GROMACS full-precision binary trajectory", ""]
piped_topological_attribute = None
piped_structural_attribute = "molsysmt.Structures"
piped_any_attribute = None
bonds_are_explicit = False
bonds_can_be_computed = False
_convert_to = {
    "file:trr": "to_file_trr",
    "molsysmt.Structures": "to_molsysmt_Structures",
}
_conversion_opt_kwargs = {"file:trr": ["output_filename"]}
_heavy_support = {"coordinates": True, "velocities": True, "box": True}
_project_numeric_query = partial(project_indexed_trajectory, TrrFileHandler)

__all__ = [
    "StructuresIterator",
    "attributes",
    "copy",
    "extract",
    "get_n_atoms_from_system",
    "get_n_structures_from_system",
    "has_attribute",
    "is_form",
]
