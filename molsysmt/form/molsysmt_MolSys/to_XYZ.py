from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_XYZ(item, atom_indices="all", structure_indices="all", skip_digestion=False):
    """Projecting native MolSys coordinates onto an independent XYZ array.

    Parameters
    ----------
    item : molsysmt.MolSys
        Source of the stored coordinates.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based atom positions, preserving request order and repetitions.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based structure positions, preserving request order and repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Independent coordinates in nm with shape (n_structures, n_atoms, 3).
        Explicit empty selections retain the zero-length axis.

    Raises
    ------
    NotCompatibleConversionError
        When coordinates are missing or a required axis is disabled.
    ArgumentError
        When an atom or structure index is invalid.

    Notes
    -----
    This projection contains only the stored positions. Use the public
    conversion report to inspect losses such as alternate locations,
    sampling metadata and boxes. Strict conversion refuses reported losses.

    .. versionadded:: 0.6.5
    """
    from molsysmt.form.molsysmt_Structures.to_XYZ import _project_coordinates

    return _project_coordinates(
        item.structures, atom_indices, structure_indices, "molsysmt.MolSys"
    )
