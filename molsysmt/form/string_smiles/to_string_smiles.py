from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:smiles")
def to_string_smiles(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from string:smiles to string:smiles.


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
    string:smiles
        Resulting object in string:smiles form.


    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(item, atom_indices=atom_indices, skip_digestion=True)
