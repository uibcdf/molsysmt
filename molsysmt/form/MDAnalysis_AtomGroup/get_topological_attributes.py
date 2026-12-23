import types

from molsysmt._private.argdigest import arg_digest

form = "MDAnalysis.AtomGroup"


@arg_digest(form=form)
def get_atom_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom name from atom in form MDAnalysis.AtomGroup.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all

    atoms = item if is_all(indices) else item[indices]
    names = getattr(atoms, "names", None)
    return atoms.indices.astype(str).tolist() if names is None else names.tolist()


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
