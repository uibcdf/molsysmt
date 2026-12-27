import types

from molsysmt._private.argdigest import arg_digest

form = "openff.Molecule"


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected OpenFF conformers without reading coordinates.

    Each conformer contributes one structure.

    Parameters
    ----------
    item : molecular system
        OpenFF object supplying the available conformers.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions to count. Repeats count separately. None and 'all'
        count the complete inventory.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected conformers, including zero for an empty scope.

    Raises
    ------
    ArgumentError
        If explicit indices exceed the available conformers.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    count = item.n_conformers
    if structure_indices is None or is_all(structure_indices):
        return count
    return len(
        validate_structure_indices(
            item,
            structure_indices,
            get_n_structures_from_system,
            count_getter=lambda _: count,
        )
    )


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
