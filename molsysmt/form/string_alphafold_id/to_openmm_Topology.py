from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def to_openmm_Topology(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from string:alphafold_id to openmm.Topology.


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
    get_missing_bonds : bool, default=True
        Infer missing connectivity before exporting. False retains only
        mapped bond declarations from the downloaded entry.

    Returns
    -------
    openmm.Topology
        Selected atoms with native identifiers and bonds from the shared chemical state.


    .. versionadded:: 1.0.0
    """

    from ..mmcif_PdbxContainers_DataContainer.to_openmm_Topology import (
        to_openmm_Topology as export,
    )
    from ._entry import container

    return export(
        container(item),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        get_missing_bonds=get_missing_bonds,
        skip_digestion=True,
    )
