import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._coordinate_files import binary_shape

form = "file:xyznpy"


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Atom count declared by the coordinate stream.


    .. versionadded:: 1.0.0
    """
    return binary_shape(item)[1]


@arg_digest(form=form)
def get_atom_index_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting atom index from atom in form file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
    indices : object, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int
        Selected zero-based atom positions, retaining repetitions.


    .. versionadded:: 1.0.0
    """
    output = np.arange(binary_shape(item)[1], dtype=int)
    if not is_all(indices):
        output = output[indices]
    return output.tolist()


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
