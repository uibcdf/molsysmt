from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_biopython_SeqRecord(item, atom_indices="all", skip_digestion=False):
    """
    Converting from pdbfixer.PDBFixer to biopython.SeqRecord.


    Parameters
    ----------
    item : molecular system
        PDBFixer model supplying the OpenMM atom and residue inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions. Each represented amino-acid group contributes once.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.SeqRecord
        Resulting object in biopython.SeqRecord form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.string_amino_acids_1.to_biopython_SeqRecord import (
        to_biopython_SeqRecord as sequence_to_biopython,
    )

    from .to_string_amino_acids_1 import to_string_amino_acids_1

    sequence = to_string_amino_acids_1(
        item, atom_indices=atom_indices, skip_digestion=True
    )
    return sequence_to_biopython(sequence, skip_digestion=True)
