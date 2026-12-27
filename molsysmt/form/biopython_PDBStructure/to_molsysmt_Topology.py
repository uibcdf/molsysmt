from molsysmt._private.argdigest import arg_digest


@arg_digest(form="biopython.PDBStructure")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from biopython.PDBStructure to molsysmt.Topology.


    Parameters
    ----------
    item : biopython.PDBStructure
        Parsed Bio.PDB models with the first model defining the inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Stable atom inventory of the first Bio.PDB model.


    .. versionadded:: 1.0.0
    """

    from ._read_native import read_native

    return read_native(item, atom_indices=atom_indices, skip_digestion=True).topology
