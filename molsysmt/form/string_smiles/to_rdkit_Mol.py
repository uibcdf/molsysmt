from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:smiles")
@dep_digest("rdkit")
def to_rdkit_Mol(item, atom_indices="all", skip_digestion=False, *, remove_hs=False):
    """
    Converting from string:smiles to rdkit.Mol.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    remove_hs : bool, default=False
        Convert ordinary hydrogens to counts with RDKit after selection.
        Keep mapped atoms, isotope labels, hydrides, molecular hydrogen
        and hydrogens required for double-bond stereo.

    Returns
    -------
    rdkit.Mol
        Graph retaining written hydrogens by default.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._smiles import read_graph

    return read_graph(item, "string:smiles", atom_indices, remove_hs)
