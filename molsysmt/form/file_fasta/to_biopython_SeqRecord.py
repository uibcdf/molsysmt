from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:fasta")
@dep_digest("Bio")
def to_biopython_SeqRecord(item, skip_digestion=False):
    """
    Reading independent Biopython sequence records in FASTA file order.


    Parameters
    ----------
    item : str or pathlib.Path
        Source FASTA sequence file.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.SeqRecord or list of biopython.SeqRecord
        One mutable record for a single occurrence, otherwise a list in
        source order. Repeated identifiers retain their separate records.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.sequence_reader import detached_records

    return detached_records(item, "fasta")
