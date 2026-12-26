from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:fasta")
@dep_digest("Bio")
def to_biopython_SeqRecord(item, skip_digestion=False):
    """
    Converting from file:fasta to biopython.SeqRecord.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.SeqRecord
        Resulting object in biopython.SeqRecord form.


    .. versionadded:: 1.0.0
    """

    from Bio import SeqIO

    # Each mutable record belongs to one result, including repeated targets.
    with open(item, encoding="utf-8") as stream:
        records = list(SeqIO.parse(stream, "fasta"))

    if len(records) == 1:
        return records[0]

    return records
