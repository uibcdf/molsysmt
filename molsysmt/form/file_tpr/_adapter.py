from os import PathLike, fspath

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import copy_file
from molsysmt.attribute.attributes import attributes as _all_attributes
from molsysmt.form._mdtraj_file import selected_structures
from molsysmt.native.tpr_file_handler import TprFileHandler

_HEADER_ATTRIBUTES = {"n_atoms", "n_structures"}
_STRUCTURAL_FIELDS = {
    "coordinates": "has_coordinates",
    "velocities": "has_velocities",
    "box": "box_nm",
}
_INVENTORY_ATTRIBUTES = {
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
}
attributes = {
    name: name in _HEADER_ATTRIBUTES | _STRUCTURAL_FIELDS.keys() | _INVENTORY_ATTRIBUTES
    for name in _all_attributes
}


def is_form(item):
    """Recognizing TPR paths without opening them."""
    return isinstance(item, (str, PathLike)) and fspath(item).lower().endswith(".tpr")


@arg_digest(form="file:tpr")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """Checking whether the TPR contains the requested structural field or inventory."""
    if not attributes.get(attribute, False):
        return False
    if include_none or attribute in _HEADER_ATTRIBUTES:
        return True
    header = TprFileHandler(molecular_system).read_header()
    if not header["supports_structure"]:
        return False
    if attribute in _STRUCTURAL_FIELDS:
        return bool(header[_STRUCTURAL_FIELDS[attribute]])
    return header["has_topology"]


@arg_digest(form="file:tpr")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting atoms from the TPR header."""
    return TprFileHandler(item).n_atoms


@arg_digest(form="file:tpr")
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting the initial conformation described by the TPR header."""
    count = TprFileHandler(item).n_structures
    return selected_structures(structure_indices, count, get_n_structures_from_system)[
        1
    ]


@arg_digest(form="file:tpr")
def copy(item, output_filename=None, skip_digestion=False):
    """Copying a compiled GROMACS run input byte for byte."""
    return copy_file(item, output_filename, caller="molsysmt.form.file_tpr.copy")
