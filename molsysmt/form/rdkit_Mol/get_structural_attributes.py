import types

from molsysmt._private.argdigest import arg_digest

from ._conformers import conformers, coordinates

form = "rdkit.Mol"


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected RDKit conformers without reading their coordinates.

    Parameters
    ----------
    item : molecular system
        RDKit molecule supplying its ordered conformer inventory.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Conformer positions to count. Repetitions count separately. None and
        'all' count the complete inventory; explicit positions are validated.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected conformers, including zero for an empty scope.

    Raises
    ------
    ArgumentError
        If explicit structure indices have invalid types or exceed the conformer axis.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    count = item.GetNumConformers()
    if structure_indices is None or is_all(structure_indices):
        return count
    indices = validate_structure_indices(
        item,
        structure_indices,
        "molsysmt.form.rdkit_Mol.get_n_structures_from_system",
        count_getter=lambda _: count,
    )
    return len(indices)


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading RDKit conformer labels in requested structure order.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule holding the conformers.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Conformer positions to query, including repetitions.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    list of str or None
        Provider IDs as labels, or None when there are no conformers.

    .. versionadded:: 1.0.0
    """
    if structure_indices is None or not item.GetNumConformers():
        return None
    return [str(c.GetId()) for c in conformers(item, structure_indices)]


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading selected Cartesian coordinates from RDKit conformers.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule holding the conformers.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atom positions in requested order, including repetitions.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Conformer positions to query, independent of their IDs.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    quantity or None
        Independent coordinates of shape (n_structures, n_atoms, 3) in
        nanometers by default. A molecule without conformers returns None.

    .. versionadded:: 1.0.0
    """
    if indices is None or structure_indices is None or not item.GetNumConformers():
        return None
    return coordinates(conformers(item, structure_indices), item.GetNumAtoms(), indices)


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading complete Cartesian structures from RDKit conformers.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule holding the conformers.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Ordered conformer positions.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    quantity or None
        Cartesian coordinates of shape (n_structures, n_atoms, 3) in
        nanometers by default, or None for a molecule without conformers.

    .. versionadded:: 1.0.0
    """
    return get_coordinates_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
