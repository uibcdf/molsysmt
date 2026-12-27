from molsysmt._private.argdigest import arg_digest


@arg_digest(form="biopython.PDBStructure")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from biopython.PDBStructure to molsysmt.Structures.


    Parameters
    ----------
    item : biopython.PDBStructure
        Parsed Bio.PDB models with the first model defining the inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Ordered models on the atom axis of the first model, including
        serial labels, occupancy and B factors when present. Coordinates
        and B factors use nm and nm² internally.

    Raises
    ------
    StructuralInconsistencyError
        If a selected model cannot be matched by chain, residue identifier
        (including insertion code), residue name, atom name and element.


    .. versionadded:: 1.0.0
    """

    from ._models import read_models

    return read_models(item, atom_indices, structure_indices)
