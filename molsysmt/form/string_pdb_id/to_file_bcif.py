from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def to_file_bcif(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from string:pdb_id to file:bcif.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : str, default='all'
        Only the full atom inventory can be represented.
    structure_indices : str, default='all'
        Only the complete set of deposited models can be represented.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:bcif
        Resulting object in file:bcif form.


    Notes
    -----
    Only complete entries can be downloaded. The file provider stages the
    response beside the destination and preserves existing data on failure.

    .. versionadded:: 1.0.0
    """

    from ..file_bcif import download
    from ._entry import download_entry

    return download_entry(
        item, "bcif", download, output_filename, atom_indices, structure_indices
    )
