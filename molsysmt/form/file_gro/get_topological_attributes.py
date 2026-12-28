import types

from molsysmt._private.argdigest import arg_digest

form = "file:gro"


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Reading the first GRO entry's atom count without inferring bonds.


    Parameters
    ----------
    item : molecular system
        Path to the GRO file.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of atoms in the first coordinate entry.


    .. versionadded:: 1.0.0
    """
    from contextlib import closing

    from .to_molsysmt_GROFileHandler import to_molsysmt_GROFileHandler

    with closing(to_molsysmt_GROFileHandler(item, skip_digestion=True)) as handler:
        return handler.entry.n_atoms


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
