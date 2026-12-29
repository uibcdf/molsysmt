from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError


@arg_digest(form="file:pir")
@dep_digest("Bio")
def to_file_fasta(item, output_filename=None, skip_digestion=False):
    """
    Converting from file:pir to file:fasta.


    Parameters
    ----------
    item : molecular system
        Argument item.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:fasta
        Resulting object in file:fasta form.


    .. versionadded:: 1.0.0
    """

    if output_filename is None:
        raise ArgumentError(
            argument="output_filename",
            caller="molsysmt.form.file_pir.to_file_fasta",
            message="output_filename is required to write a file:fasta.",
        )

    from molsysmt._private.sequence_reader import sequence_records
    from molsysmt._private.sequence_writer import write_records

    records = sequence_records(item, "pir")

    return write_records(records, output_filename, "fasta", source="file:pir")
