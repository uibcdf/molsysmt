import types

from molsysmt._private.argdigest import arg_digest

form = "openff.Topology"


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected OpenFF position sets without reading coordinates.

    A periodic cell or one positioned molecule supplies one structure.
    Combining independent molecules requires the explicit conversion
    option ``use_first_conformers=True``.

    Parameters
    ----------
    item : molecular system
        OpenFF object supplying the available position sets.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions to count. Repeats count separately. None and 'all'
        count the complete inventory.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected position sets, including zero for an empty scope.

    Raises
    ------
    ArgumentError
        If explicit indices exceed the available position sets.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    from ._geometry import describe_geometry

    count = describe_geometry(item).n_structures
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
