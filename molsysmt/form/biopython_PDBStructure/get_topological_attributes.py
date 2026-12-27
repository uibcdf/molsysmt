"""Count Bio.PDB atoms on the canonical first-model inventory."""

from molsysmt._private.argdigest import arg_digest

from ._models import first_model

__all__ = ["get_n_atoms_from_system"]


@arg_digest(form="biopython.PDBStructure")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting atoms in the reference model.

    Parameters
    ----------
    item : biopython.PDBStructure
        Parsed Bio.PDB structure.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    int
        Atom count in the first model.

    .. versionadded:: 1.0.0
    """
    return sum(1 for _ in first_model(item).get_atoms())
