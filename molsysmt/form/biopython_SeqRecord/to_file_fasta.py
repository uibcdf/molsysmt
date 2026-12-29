from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError


@arg_digest(form="biopython.SeqRecord")
@dep_digest("Bio")
def to_file_fasta(item, output_filename=None, skip_digestion=False):
    """
    Converting from biopython.SeqRecord to file:fasta.


    Parameters
    ----------
    item : molecular system
        Complete sequence record, including the header metadata to export.
    output_filename : str or pathlib.Path, default=None
        Destination replaced only after the complete document is written.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:fasta
        Resulting object in file:fasta form.


    Raises
    ------
    NotCompatibleConversionError
        If the sequence is absent or any selected letter is undefined.

    .. versionadded:: 1.0.0
    """

    if output_filename is None:
        raise ArgumentError(
            argument="output_filename",
            caller="molsysmt.form.biopython_SeqRecord.to_file_fasta",
            message="output_filename is required to write a file:fasta.",
        )

    from molsysmt._private.sequence_writer import write_records

    records = item if isinstance(item, list) else (item,)

    return write_records(
        records, output_filename, "fasta", source="biopython.SeqRecord"
    )
