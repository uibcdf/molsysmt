from os import PathLike, fspath

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import copy_file
from molsysmt._private.variables import is_all
from molsysmt.attribute.attributes import attributes as _all_attributes
from molsysmt.form._mdtraj_file import selected_structures
from molsysmt.native.trr_file_handler import TrrFileHandler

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
    """Recognizing TRR paths without opening them."""
    return isinstance(item, (str, PathLike)) and fspath(item).lower().endswith(".trr")


@arg_digest(form="file:trr")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """Checking fields represented by the TRR form."""
    if not attributes.get(attribute, False):
        return False
    if include_none or attribute not in {"coordinates", "velocities", "box"}:
        return True
    with TrrFileHandler(molecular_system) as reader:
        return reader.has_field(attribute)


@arg_digest(form="file:trr")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting atoms from TRR structure headers."""
    with TrrFileHandler(item) as reader:
        return reader.n_atoms


@arg_digest(form="file:trr")
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting TRR structures on the selected positional axis."""
    with TrrFileHandler(item) as reader:
        return selected_structures(
            structure_indices, len(reader), get_n_structures_from_system
        )[1]


@arg_digest(form="file:trr")
def copy(item, output_filename=None, skip_digestion=False):
    """Copying the original TRR bytes, including fields outside Structures."""
    return copy_file(item, output_filename, caller="molsysmt.form.file_trr.copy")


@arg_digest(form="file:trr")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    copy_if_all=True,
    skip_digestion=False,
):
    """Writing a complete or selected TRR in the requested source order."""
    if is_all(atom_indices) and is_all(structure_indices):
        if copy_if_all or output_filename is not None:
            return copy(item, output_filename=output_filename, skip_digestion=True)
        return item
    with TrrFileHandler(item) as reader:
        return reader.write_selection(structure_indices, atom_indices, output_filename)
