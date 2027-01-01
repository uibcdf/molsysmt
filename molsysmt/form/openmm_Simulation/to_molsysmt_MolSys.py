from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Reading a Simulation and its current state into a native system.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Allow template inference when the source topology has no bonds.
        False keeps the declared graph for the native inventory.

    Returns
    -------
    molsysmt.MolSys
        Selected topology, bonds, coordinates, velocities, box and time.

    Notes
    -----
    Topology and Context particle counts must agree. The selected inventory
    defines the order of both coordinates and velocities.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..openmm_Topology._read_native import read_native
    from ..openmm_Topology._selection import retained_atoms
    from ._pose import check_particle_count
    from .to_molsysmt_Structures import to_molsysmt_Structures

    check_particle_count(item, to_molsysmt_MolSys)
    atoms = retained_atoms(item.topology, atom_indices, to_molsysmt_MolSys)
    output = read_native(
        item.topology,
        get_missing_bonds=get_missing_bonds,
        atom_indices=atoms,
        skip_digestion=True,
    )
    output.structures = to_molsysmt_Structures(
        item,
        atom_indices=atoms,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return output
