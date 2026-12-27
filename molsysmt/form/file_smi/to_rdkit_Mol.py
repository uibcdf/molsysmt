from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:smi")
@dep_digest("rdkit")
def to_rdkit_Mol(item, atom_indices="all", skip_digestion=False, *, remove_hs=False):
    """
    Converting from file:smi to rdkit.Mol.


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
        Graph in file order with written hydrogens by default. Named records
        retain a label on each of their atoms.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._smiles import read_graph

    return read_graph(item, "file:smi", atom_indices, remove_hs)
