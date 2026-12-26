import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
@dep_digest("Bio")
def to_biopython_SeqRecord(item, atom_indices="all", skip_digestion=False):
    """
    Converting from molsysmt.MolSys to biopython.SeqRecord.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Selected atoms contribute their groups once in native order. With
        'all', the complete group table is used even for a sequence-only system.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.SeqRecord
        Resulting object in biopython.SeqRecord form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.form.biopython_Seq.to_biopython_SeqRecord import (
        to_biopython_SeqRecord as as_record,
    )

    from . import get_group_index_from_atom
    from .to_biopython_Seq import to_biopython_Seq

    groups = "all"
    if not is_all(atom_indices):
        groups = np.unique(
            get_group_index_from_atom(item, indices=atom_indices, skip_digestion=True)
        )
    sequence = to_biopython_Seq(item, group_indices=groups, skip_digestion=True)
    return as_record(sequence, skip_digestion=True)
