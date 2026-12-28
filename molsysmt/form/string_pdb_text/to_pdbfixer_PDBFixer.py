from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
@dep_digest("pdbfixer")
def to_pdbfixer_PDBFixer(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting PDB text to a PDBFixer object.

    Read one model with the original serials, cell and explicit bonds.
    A complete inventory keeps deposited sequences and modifications.

    Parameters
    ----------
    item : str
        PDB-formatted text containing the molecular system to read.
    atom_indices : str, int, list, tuple, or numpy.ndarray, default='all'
        Positions to retain once in source order. A subset clears sequence
        and modification records tied to the full source inventory.
    structure_indices : str, int, list, tuple, or numpy.ndarray, default='all'
        One zero-based model position. The default selects model zero.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion and validation mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        PDBFixer object containing the requested subset.

    Raises
    ------
    NotImplementedMethodError
        If the request selects zero or multiple models explicitly.
    StructuralInconsistencyError
        If the chosen model differs in atom record identity or order from
        the first model.
    LibraryNotFoundError
        If the optional PDBFixer package is unavailable.
    ImportError
        If PDBFixer or one of its dependencies fails to import. The original
        exception is preserved.

    Notes
    -----
    Dependency availability is checked even when ``skip_digestion=True``.

    Examples
    --------
    >>> from pathlib import Path
    >>> import molsysmt as msm
    >>> pdb_path = Path(msm.systems['Trp-Cage']['1l2y.pdb'])
    >>> molsys = to_pdbfixer_PDBFixer(pdb_path.read_text())
    >>> molsys.topology.getNumAtoms()
    304

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Form_pdbfixer_PDBFixer` for PDBFixer capabilities and availability.

    .. versionadded:: 1.0.0
    """

    from ..file_pdb._openmm_models import read_pdbfixer

    return read_pdbfixer(
        item, atom_indices, structure_indices, to_pdbfixer_PDBFixer, text=True
    )
