from molsysmt._private.argdigest import arg_digest

from ._inventory import read_inventory


@arg_digest(form="file:top")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting particles across all GROMACS molecule occurrences.

    Parameters
    ----------
    item : file:top
        GROMACS topology, including its referenced files.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    int
        Number of atoms after expanding the molecule list.

    .. versionadded:: 1.0.0
    """
    return len(read_inventory(item)["atom_ids"])


__all__ = ["get_n_atoms_from_system"]
