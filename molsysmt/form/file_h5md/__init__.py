from functools import partial
from os import PathLike, fspath

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import copy_file
from molsysmt._private.variables import is_all
from molsysmt.attribute.attributes import attributes as _all_attributes
from molsysmt.form._mdtraj_trajectory import project_indexed_trajectory
from molsysmt.native.h5md_file_handler import H5mdFileHandler, _positions

from .iterators import StructuresIterator

form_name = "file:h5md"
form_type = "file"
form_info = [
    "H5MD trajectory with a fixed particle population",
    "https://www.nongnu.org/h5md/",
]
piped_topological_attribute = None
piped_structural_attribute = "molsysmt.Structures"
piped_any_attribute = None
bonds_are_explicit = False
bonds_can_be_computed = False
_convert_to = {"molsysmt.Structures": "to_molsysmt_Structures"}
_heavy_support = {"coordinates": True, "velocities": True, "box": True}
_project_numeric_query = partial(project_indexed_trajectory, H5mdFileHandler)

_ATTRIBUTES = {
    "atom_index",
    "structure_index",
    "n_atoms",
    "n_structures",
    "coordinates",
    "velocities",
    "box",
    "time",
    "structure_id",
}
attributes = {name: name in _ATTRIBUTES for name in _all_attributes}


def is_form(item):
    """Recognizing H5MD paths by their specific extension."""
    return isinstance(item, (str, PathLike)) and fspath(item).lower().endswith(".h5md")


@arg_digest(form="file:h5md")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """Checking which attributes this H5MD trajectory provides."""
    if not attributes.get(attribute, False):
        return False
    if include_none or attribute in {
        "n_atoms",
        "n_structures",
        "atom_index",
        "structure_index",
    }:
        return True
    with H5mdFileHandler(molecular_system) as reader:
        return reader.has_field(attribute)


@arg_digest(form="file:h5md")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting atoms on the fixed H5MD particle axis."""
    with H5mdFileHandler(item) as reader:
        return reader.n_atoms


@arg_digest(form="file:h5md")
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting positions on the selected H5MD structure axis."""
    with H5mdFileHandler(item) as reader:
        if is_all(structure_indices):
            return len(reader)
        return len(_positions(structure_indices, len(reader), "structure_indices"))


@arg_digest(form="file:h5md")
def copy(item, output_filename=None, skip_digestion=False):
    """Copying the whole H5MD file with its original fields."""
    return copy_file(item, output_filename, caller="molsysmt.form.file_h5md.copy")


__all__ = [
    "StructuresIterator",
    "attributes",
    "copy",
    "get_n_atoms_from_system",
    "get_n_structures_from_system",
    "has_attribute",
    "is_form",
]
