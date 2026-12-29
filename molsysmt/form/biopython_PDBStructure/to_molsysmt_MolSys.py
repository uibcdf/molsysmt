from molsysmt._private.argdigest import arg_digest


@arg_digest(form="biopython.PDBStructure")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from biopython.PDBStructure to molsysmt.MolSys.


    Parameters
    ----------
    item : biopython.PDBStructure
        Parsed Bio.PDB models with the first model defining the inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        First-model inventory and selected models aligned by site identity.
        Insertion codes remain part of group IDs. Occupancy and B factors
        follow the coordinate axes. Bio.PDB supplies no bond table, so
        ``chemical_states`` is None. Bond counts and connected components
        require a separate source of connectivity.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.native import MolSys

    # Match the canonical native topology order across every source domain.
    if not is_all(atom_indices):
        atom_indices = sorted(atom_indices)

    from ._read_native import read_topology
    from .to_molsysmt_Structures import to_molsysmt_Structures

    topology = read_topology(item, atom_indices=atom_indices)
    structures = to_molsysmt_Structures(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    return MolSys._from_partial_domains(topology=topology, structures=structures)
