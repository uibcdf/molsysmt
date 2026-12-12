from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
@dep_digest("MDAnalysis")
def to_MDAnalysis_topology_PDBParser(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from file:pdb to MDAnalysis.topology.PDBParser.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported. The parser always opens the complete PDB.
    structure_indices : str, default='all'
        Only 'all' is supported. The result has no selectable structure axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    MDAnalysis.topology.PDBParser
        Resulting object in MDAnalysis.topology.PDBParser form.


    .. versionadded:: 1.0.0
    """

    from MDAnalysis.topology import PDBParser

    from molsysmt.form._whole_reader import require_whole_reader

    require_whole_reader(
        atom_indices,
        structure_indices,
        method="opening a PDBParser",
        target="molsysmt.MolSys",
    )
    tmp_item = PDBParser.PDBParser(item)

    return tmp_item
