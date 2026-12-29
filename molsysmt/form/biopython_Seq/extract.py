from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="biopython.Seq")
@dep_digest("Bio")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting selected sequence positions from form biopython.Seq.


    Parameters
    ----------
    item : molecular system
        Source sequence.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Sequence-position indices to include, retaining the legacy adapter
        parameter name. These are group positions, not an atomic topology.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is accepted because the sequence has no structures.
    copy_if_all : bool, default=True
        Whether an all-position extraction creates an independent copy.
        If False, return the source object for that extraction.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.Seq
        Selected positions retain the source letters and any undefined
        positions, including in a repeated or reordered selection.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._sequence_topology import require_no_structures

    require_no_structures(structure_indices, caller=__name__, form="biopython.Seq")
    if is_all(atom_indices):
        if copy_if_all:
            from .copy import copy

            tmp_item = copy(item, skip_digestion=True)
        else:
            tmp_item = item
    else:
        from molsysmt.form._sequence_selection import select_biopython

        tmp_item = select_biopython(item, atom_indices, caller=__name__)

    return tmp_item
