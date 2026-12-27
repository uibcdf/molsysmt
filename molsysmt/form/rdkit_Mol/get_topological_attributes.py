import types

from molsysmt._private.argdigest import arg_digest

form = "rdkit.Mol"


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting RDKit atoms independently of conformers and chemical annotations.

    Parameters
    ----------
    item : rdkit.Mol
        Graph whose stored atoms define the inventory.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    int
        Number of graph vertices, including explicit hydrogen atoms.

    .. versionadded:: 1.0.0
    """
    return item.GetNumAtoms()


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
