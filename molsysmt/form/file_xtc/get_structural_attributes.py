import types

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_file import selected_structures
from molsysmt.native.xtc_file_handler import XtcFileHandler

from .to_molsysmt_Structures import to_molsysmt_Structures

form = "file:xtc"


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form file:xtc.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of requested structures in the XTC trajectory.


    .. versionadded:: 1.0.0
    """
    with XtcFileHandler(item) as reader:
        _, count = selected_structures(
            structure_indices, len(reader), get_n_structures_from_system
        )
        return count


@arg_digest(form=form)
def get_structure_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """Getting positional XTC structure indices from the header index alone."""
    with XtcFileHandler(item) as reader:
        indices, count = selected_structures(
            structure_indices, len(reader), get_structure_index_from_system
        )
        if isinstance(indices, slice):
            return list(range(count))
        return indices.tolist()


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Getting XTC coordinates for the selected atom and structure axes in nm."""
    return to_molsysmt_Structures(
        item, indices, structure_indices, skip_digestion=True
    ).coordinates


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Getting all XTC atom coordinates for the selected structures in nm."""
    return get_coordinates_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Getting periodic box vectors in nm for the selected XTC structures."""
    return to_molsysmt_Structures(item, [], structure_indices, skip_digestion=True).box


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """Getting times in ps for the selected XTC structures."""
    return to_molsysmt_Structures(item, [], structure_indices, skip_digestion=True).time


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """Getting the stored XTC step labels for the selected structures."""
    return to_molsysmt_Structures(
        item, [], structure_indices, skip_digestion=True
    ).structure_id


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
