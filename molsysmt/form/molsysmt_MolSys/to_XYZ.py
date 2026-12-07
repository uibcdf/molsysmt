from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_XYZ(item, atom_indices="all", structure_indices="all", skip_digestion=False):
    """
    Projecting a native molecular system onto its coordinate array.

    Parameters
    ----------
    item : molsysmt.MolSys
        Native system supplying the coordinates.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based atom positions to include in the projection.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based structure positions. Request order and repetitions are retained.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Positions in nanometers with shape (n_structures, n_atoms, 3).


    Notes
    -----
    The public conversion report identifies selected atom labels and sampling
    metadata that the array cannot encode. Use ``msm.convert(..., strict=True)``
    to refuse reported losses.

    .. versionadded:: 0.6.5
    """

    from . import get_coordinates_from_atom

    tmp_item = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    return tmp_item
