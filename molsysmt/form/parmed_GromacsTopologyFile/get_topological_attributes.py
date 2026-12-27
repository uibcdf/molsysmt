"""Count the inventory without building the native hierarchy."""

from molsysmt._private.argdigest import arg_digest

__all__ = ["get_n_atoms_from_system"]


@arg_digest(form="parmed.GromacsTopologyFile")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting atoms across all parsed molecule copies.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
        Parsed GROMACS topology.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    int
        Number of atoms in the expanded inventory.

    .. versionadded:: 1.0.0
    """
    return len(item.atoms)
