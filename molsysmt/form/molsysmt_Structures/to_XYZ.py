from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.Structures")
def to_XYZ(item, atom_indices="all", structure_indices="all", skip_digestion=False):
    """Projecting native Structures coordinates onto an independent XYZ array.

    Parameters
    ----------
    item : molsysmt.Structures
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

    .. versionadded:: 1.0.0
    """
    return _project_coordinates(
        item, atom_indices, structure_indices, "molsysmt.Structures"
    )


def _missing_coordinates(structures, atoms, rows):
    """Distinguish unavailable positions from an explicit empty projection."""
    from .has_attribute import has_attribute

    return (
        structures is None
        or atoms is None
        or rows is None
        or not has_attribute(structures, "coordinates", skip_digestion=True)
    )


def _project_coordinates(structures, atoms, rows, source):
    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._recorda import record_conversion_result
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    if _missing_coordinates(structures, atoms, rows):
        raise NotCompatibleConversionError(
            source,
            "XYZ",
            {"coordinates"},
            caller=source + ".to_XYZ",
            message="XYZ requires stored coordinates and both atom and structure axes.",
        )

    validate_element_indices(
        structures,
        atoms,
        "atom",
        "atom_indices",
        source + ".to_XYZ",
        count_getter=lambda _: structures.n_atoms,
    )
    validate_structure_indices(
        structures,
        rows,
        source + ".to_XYZ",
        count_getter=lambda _: structures.n_structures,
    )
    result = structures.get_coordinates(
        indices=atoms, structure_indices=rows, skip_digestion=True
    )
    record_conversion_result(
        "coordinate_projection",
        n_structures=int(result.shape[0]),
        n_atoms=int(result.shape[1]),
        length_unit="nm",
        positions="stored",
    )
    return result
