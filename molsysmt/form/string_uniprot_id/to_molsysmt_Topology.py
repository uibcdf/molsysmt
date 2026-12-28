from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:uniprot_id")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from string:uniprot_id to molsysmt.Topology.


    Parameters
    ----------
    item : str
        UniProt accession such as ``P52270`` or ``uniprot_id:P52270``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for a sequence record.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Group hierarchy with the FASTA record identity and no synthetic atoms.


    .. versionadded:: 1.0.0
    """

    from ._entry import require_record, topology

    require_record(atom_indices)
    return topology(item)
