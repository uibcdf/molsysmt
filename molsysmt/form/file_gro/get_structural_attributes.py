import types

from molsysmt._private.argdigest import arg_digest

form = "file:gro"


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading selected positions from the first GRO entry.


    Parameters
    ----------
    item : molecular system
        Path to a GRO file.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in the first entry.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or none
        Coordinates with shape (n_structures, n_atoms, 3), stored in nm.
        Disabled axes return None.


    .. versionadded:: 1.0.0
    """
    from molsysmt.basic import convert
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_coordinates_from_atom as aux_get,
    )

    tmp_item = convert(item, to_form="molsysmt.Structures", skip_digestion=True)
    return aux_get(
        tmp_item,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
