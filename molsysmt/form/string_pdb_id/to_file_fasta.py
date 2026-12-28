from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def to_file_fasta(
    item,
    output_filename=None,
    skip_digestion=False,
    *,
    atom_indices="all",
    structure_indices="all",
):
    """
    Converting from string:pdb_id to file:fasta.


    Parameters
    ----------
    item : molecular system
        PDB accession, with or without an identifier prefix.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    atom_indices : str, default='all'
        Only the complete entry has a deposited sequence.
    structure_indices : str, default='all'
        Only the complete entry can be requested.

    Returns
    -------
    file:fasta
        Resulting object in file:fasta form.


    .. versionadded:: 1.0.0
    """

    from ._entry import download_entry

    return download_entry(
        item, "fasta", _download, output_filename, atom_indices, structure_indices
    )


def _download(code, output_filename):
    from molsysmt._private.download import download_with_retries

    return download_with_retries(
        url=f"https://www.rcsb.org/fasta/entry/{code}",
        output_filename=output_filename,
        resource=f"{code}.fasta",
        provider="RCSB PDB",
        caller="molsysmt.form.string_pdb_id.to_file_fasta",
    )
