from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


@arg_digest(form="openmm.System")
@dep_digest("openmm")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a complete OpenMM particle and force model.


    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : bool, default=True
        Copy the complete System by default. False reuses the original.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.System
        The complete particle model with its forces, constraints and default box.

    Raises
    ------
    NotImplementedMethodError
        If a particle or structure subset is requested.


    .. versionadded:: 1.0.0
    """

    if is_all(atom_indices) and is_all(structure_indices):
        return item.__copy__() if copy_if_all else item
    raise NotImplementedMethodError()
