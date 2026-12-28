from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def to_string_pdb_id(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from string:pdb_id to string:pdb_id.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : str, default='all'
        Only the full atom inventory can be represented.
    structure_indices : str, default='all'
        Only the complete set of deposited models can be represented.
    copy_if_all : object, default=True
        Both choices preserve the immutable identifier.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:pdb_id
        Original identifier with its exact spelling, without a network request.


    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
