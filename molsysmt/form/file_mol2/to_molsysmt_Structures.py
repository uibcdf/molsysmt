from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:mol2 to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Coordinate columns in request order, including repeated positions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_MolSys.to_molsysmt_Structures import (
        to_molsysmt_Structures as molsysmt_MolSys_to_molsysmt_Structures,
    )

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    native = to_molsysmt_MolSys(item, skip_digestion=True)
    return molsysmt_MolSys_to_molsysmt_Structures(
        native,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=False,
    )
