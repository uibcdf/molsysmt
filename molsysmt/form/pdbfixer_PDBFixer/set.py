from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError

__all__ = [
    "set_group_name_to_group",
    "set_coordinates_to_atom",
    "set_coordinates_to_system",
]


@arg_digest(form="pdbfixer.PDBFixer")
def set_group_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Rejecting group renaming without updating PDBFixer repair state.


    Parameters
    ----------
    item : molecular system
        Repair object whose inventory must remain unchanged.
    indices : object, default='all'
        Selected groups.
    value : object, default=None
        Requested group labels.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    raise NotImplementedMethodError(
        method="renaming groups in a PDBFixer repair object",
        caller=set_group_name_to_group,
    )


@arg_digest(form="pdbfixer.PDBFixer")
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting selected positions in a PDBFixer pose.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Repair object whose positions will be replaced in memory.
    indices : str or list of int, default='all'
        Distinct atom positions in assignment order.
    structure_indices : str or list of int, default='all'
        The single pose, selected by 'all' or [0].
    value : quantity, default=None
        Finite length coordinates of shape (1, n_selected_atoms, 3).
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    The edit keeps the topology, box, sequence records and repair decisions.
    It does not run a repair step.

    .. versionadded:: 1.0.0
    """
    from ..openmm_Modeller._positions import assign_positions

    assign_positions(item, indices, structure_indices, value, set_coordinates_to_atom)


@arg_digest(form="pdbfixer.PDBFixer")
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Replacing the full PDBFixer pose without changing its topology.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Repair object to update in memory.
    structure_indices : str or list of int, default='all'
        The single pose, selected by 'all' or [0].
    value : quantity, default=None
        Finite length coordinates of shape (1, n_atoms, 3).
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    return set_coordinates_to_atom(
        item, structure_indices=structure_indices, value=value, skip_digestion=True
    )
