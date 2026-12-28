from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:uniprot_id")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form string:uniprot_id.


    Parameters
    ----------
    item : str
        UniProt accession such as ``P52270`` or ``uniprot_id:P52270``.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:uniprot_id
        Resulting object in string:uniprot_id form.


    .. versionadded:: 1.0.0
    """

    return item
