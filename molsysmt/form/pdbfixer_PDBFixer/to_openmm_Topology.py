from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_openmm_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from pdbfixer.PDBFixer to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        PDBFixer source of the OpenMM topology.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atoms to retain once each, in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source pose indices. The topology has no coordinate axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        Independent inventory with retained labels, formal charges, mutual bonds
        and the source periodic box.


    .. versionadded:: 1.0.0
    """

    from ..openmm_Topology.extract import extract as extract_openmm_Topology
    from ._selection import retained_atoms
    from .get_structural_attributes import _selected_structure_indices

    _selected_structure_indices(item, structure_indices)
    return extract_openmm_Topology(
        item.topology,
        atom_indices=retained_atoms(item, atom_indices, to_openmm_Topology),
        skip_digestion=True,
    )
