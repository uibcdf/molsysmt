from molsysmt._private.argdigest import arg_digest

__all__ = ["set_coordinates_to_atom", "set_coordinates_to_system"]


@arg_digest(form="openmm.Modeller")
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting selected positions in a Modeller pose.

    Parameters
    ----------
    item : openmm.Modeller
        Modeller object whose positions will be replaced in memory.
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
    The replacement keeps the source length unit, topology and periodic cell.

    .. versionadded:: 1.0.0
    """
    from ._positions import assign_positions

    assign_positions(item, indices, structure_indices, value, set_coordinates_to_atom)


@arg_digest(form="openmm.Modeller")
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Replacing the full Modeller pose without changing its topology.

    Parameters
    ----------
    item : openmm.Modeller
        Modeller object to update in memory.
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
