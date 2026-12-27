from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.StructuresDict")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting selected observations from a structural dictionary.


    Parameters
    ----------
    item : molecular system
        Structural dictionary with aligned series.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : bool, default=True
        Whether a copy is returned when every atom and every structure is extracted.
        With False the same object is returned.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.StructuresDict
        Resulting object in molsysmt.StructuresDict form.


    .. versionadded:: 1.0.0
    """

    from copy import deepcopy

    if is_all(atom_indices) and is_all(structure_indices):
        return deepcopy(item) if copy_if_all else item

    from molsysmt.form.molsysmt_Structures.to_molsysmt_StructuresDict import (
        to_molsysmt_StructuresDict,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    selected = to_molsysmt_Structures(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return to_molsysmt_StructuresDict(selected, skip_digestion=True)
