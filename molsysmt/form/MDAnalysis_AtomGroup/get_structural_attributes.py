import types

from molsysmt._private.argdigest import arg_digest

form = "MDAnalysis.AtomGroup"


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form MDAnalysis.AtomGroup.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.form.MDAnalysis_Universe.get_structural_attributes import (
        get_coordinates_from_atom as aux_get,
    )

    if getattr(item.universe, "trajectory", None) is None or structure_indices is None:
        return None
    indices = item.indices if is_all(indices) else item.indices[indices]
    return aux_get(
        item.universe,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
