from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:fasta")
@dep_digest("Bio")
def to_biopython_Seq(item, skip_digestion=False):
    """
    Converting from file:fasta to biopython.Seq.


    Parameters
    ----------
    item : molecular system
        Source FASTA path. Record order and repeated identifiers are retained.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.Seq
        One sequence for a single record or an ordered list otherwise.
        Record headers are omitted.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.sequence_reader import sequence_values

    return sequence_values(item, "fasta", as_text=False)
