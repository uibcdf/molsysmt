from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:uniprot_id")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Retaining a whole UniProt accession without retrieving the record.


    Parameters
    ----------
    item : str
        UniProt accession such as ``P52270`` or ``uniprot_id:P52270``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for a sequence record.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for this complete resource.
    copy_if_all : bool, default=True
        The immutable identifier retains its original spelling in either case.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:uniprot_id
        Resulting object in string:uniprot_id form.


    .. versionadded:: 1.0.0
    """

    from ._entry import require_record

    require_record(atom_indices, structure_indices)
    return item
