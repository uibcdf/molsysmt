"""Read either positional axis and the optional orthorhombic dimensions."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.native.mdcrd_file_handler import _positions

form = "molsysmt.MDCRDFileHandler"


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """Returning the declared atom count per structure."""
    return item.n_atoms


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting requested particle positions, including repeated entries."""
    return len(_positions(indices, item.n_atoms, "atom"))


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected occurrences of the fixed-width records."""
    return len(_positions(structure_indices, len(item), "structure"))


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """Returning zero-based particle positions in request order."""
    return list(_positions(indices, item.n_atoms, "atom"))


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading Cartesian positions in the active length unit, nm by default."""
    return item._read(indices, structure_indices).coordinates


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading all selected Cartesian coordinates in nm by default."""
    return item._read(structure_indices=structure_indices).coordinates


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading diagonal cell vectors in nm by default when supplied."""
    return item._read([], structure_indices).box
