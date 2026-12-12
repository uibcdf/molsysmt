from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.topology.PDBParser")
def to_MDAnalysis_topology_PDBParser(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from MDAnalysis.topology.PDBParser to MDAnalysis.topology.PDBParser.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported by a whole-file parser.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported. The parser holds no structure selection.
    copy_if_all : object, default=True
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    MDAnalysis.topology.PDBParser
        Resulting object in MDAnalysis.topology.PDBParser form.


    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
