from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form string:pdb_id.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:pdb_id
        The original immutable identifier, with its exact spelling.


    .. versionadded:: 1.0.0
    """

    return item
