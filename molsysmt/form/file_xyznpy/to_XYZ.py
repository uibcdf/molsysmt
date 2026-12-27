from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:xyznpy")
def to_XYZ(item, atom_indices="all", structure_indices="all", skip_digestion=False):
    """
    Converting from file:xyznpy to XYZ.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    XYZ
        Selected coordinates read in nm and converted to the active length unit.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._coordinate_files import record_document

    from .get_structural_attributes import get_coordinates_from_atom

    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    record_document("read", shape=coordinates.shape, atom_order="requested")
    return coordinates
