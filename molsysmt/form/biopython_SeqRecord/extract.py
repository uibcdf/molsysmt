from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


@arg_digest(form="biopython.SeqRecord")
@dep_digest("Bio")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a full sequence record from form biopython.SeqRecord.


    Parameters
    ----------
    item : molecular system
        Source sequence record, with its annotations and features.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Legacy adapter selection parameter. Only 'all' is supported; selecting
        record positions requires annotation and feature remapping.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is accepted because the sequence has no structures.
    copy_if_all : bool, default=True
        Whether an all-position extraction creates an independent copy.
        If False, return the source object for that extraction.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.SeqRecord
        Resulting object in biopython.SeqRecord form.

    Raises
    ------
    NotImplementedMethodError
        If a subset of record positions is requested.

    .. versionadded:: 1.0.0
    """

    from molsysmt.form._sequence_topology import require_no_structures

    require_no_structures(
        structure_indices, caller=__name__, form="biopython.SeqRecord"
    )
    if is_all(atom_indices):
        if copy_if_all:
            from .copy import copy

            tmp_item = copy(item, skip_digestion=True)
        else:
            tmp_item = item
    else:
        raise NotImplementedMethodError

    return tmp_item
