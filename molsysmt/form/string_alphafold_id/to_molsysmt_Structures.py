from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from string:alphafold_id to molsysmt.Structures.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Coordinates in nm and available observations in the requested
        order, including repeated positions on either axis.


    .. versionadded:: 1.0.0
    """

    from ..mmcif_PdbxContainers_DataContainer.to_molsysmt_Structures import (
        to_molsysmt_Structures as project,
    )
    from ._entry import container

    return project(
        container(item),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
