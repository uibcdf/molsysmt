from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:smi")
def to_string_smiles(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from file:smi to string:smiles.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions of written atoms, including explicit hydrogens. A graph
        subset uses RDKit and may change implicit hydrogen counts.

    Returns
    -------
    str or list of str
        One string per retained record in file order. A single retained
        record returns a scalar. Record names are omitted.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._smiles import projected_records

    results = ["smiles:" + text for text, _ in projected_records(item, atom_indices)]
    return results[0] if len(results) == 1 else results
