"""Count the resident Bio.PDB model axis without extracting coordinates."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

__all__ = ["get_n_structures_from_system"]


@arg_digest(form="biopython.PDBStructure")
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected Bio.PDB models.

    Parameters
    ----------
    item : biopython.PDBStructure
        Parsed Bio.PDB structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Model positions, independent of their serial labels.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    int
        Number of requested models, including repeated positions.

    .. versionadded:: 1.0.0
    """
    return len(item) if is_all(structure_indices) else len(structure_indices)
