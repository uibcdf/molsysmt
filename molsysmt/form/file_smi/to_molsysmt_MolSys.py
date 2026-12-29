from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:smi")
@dep_digest("rdkit")
def to_molsysmt_MolSys(item, atom_indices="all", skip_digestion=False):
    """
    Converting from file:smi to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Path to the SMILES records.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Native graph with per-bond multiplicity evidence for supported
        notation. Inspect it with `molsysmt.physchem.get_chemical_readiness`.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._smiles import to_native

    return to_native(item, "file:smi", atom_indices)
