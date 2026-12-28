from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from string:pdb_text to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.pdb_reader import pdb_reader
    from molsysmt.form.molsysmt_PDBFileHandler.to_molsysmt_Structures import (
        to_molsysmt_Structures as read_structures,
    )

    with pdb_reader(item) as reader:
        return read_structures(
            reader,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
