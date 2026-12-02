import types

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_file import count_structures

form = "file:xtc"


@arg_digest(form=form)
@dep_digest("mdtraj")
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
    return count_structures(item, structure_indices)


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
