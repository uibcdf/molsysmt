from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:uniprot_id")
def to_file_fasta(item, atom_indices="all", output_filename=None, skip_digestion=False):
    """
    Converting from string:uniprot_id to file:fasta.


    Parameters
    ----------
    item : str
        UniProt accession such as ``P52270`` or ``uniprot_id:P52270``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for a sequence record.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:fasta
        Resulting object in file:fasta form.


    Notes
    -----
    A generated path belongs to the caller after a successful write. An
    explicit destination is replaced only after validating the accession
    and closing the complete staged file. The public conversion dispatcher
    requires a destination path.

    .. versionadded:: 1.0.0
    """

    import os
    import tempfile
    from pathlib import Path

    from ._entry import record, require_record

    require_record(atom_indices)
    text, _, _, _ = record(item)
    parent = Path(output_filename).parent if output_filename is not None else None
    fd, staged = tempfile.mkstemp(dir=parent, suffix=".fasta")
    try:
        try:
            stream = os.fdopen(fd, "w", encoding="utf-8", newline="")
        except BaseException:
            os.close(fd)
            raise
        with stream:
            stream.write(text)
        if output_filename is None:
            return staged
        os.replace(staged, output_filename)
        return output_filename
    except BaseException:
        Path(staged).unlink(missing_ok=True)
        raise
