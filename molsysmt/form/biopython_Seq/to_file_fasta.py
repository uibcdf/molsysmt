from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError


@arg_digest(form="biopython.Seq")
@dep_digest("Bio")
def to_file_fasta(
    item,
    output_filename=None,
    id="sequence",
    name="sequence",
    description="",
    skip_digestion=False,
    *,
    group_indices="all",
):
    """
    Converting from biopython.Seq to file:fasta.


    Parameters
    ----------
    item : molecular system
        Source sequence. All positions written to the file must have letters.
    output_filename : str or pathlib.Path, default=None
        Destination replaced only after the complete document is written.
    id : object, default='sequence'
        Sequence identifier for the output record.
    name : object, default='sequence'
        Single-line name of the sequence record.
    description : object, default=''
        Single-line description written to the sequence header.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    group_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based sequence positions in the requested order, including repeats.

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
            caller="molsysmt.form.biopython_Seq.to_file_fasta",
            message="output_filename is required to write a file:fasta.",
        )

    from molsysmt._private.sequence_writer import write_records

    from .to_biopython_SeqRecord import to_biopython_SeqRecord

    record = to_biopython_SeqRecord(
        item,
        group_indices=group_indices,
        id=id,
        name=name,
        description=description,
        skip_digestion=True,
    )

    return write_records((record,), output_filename, "fasta", source="biopython.Seq")
