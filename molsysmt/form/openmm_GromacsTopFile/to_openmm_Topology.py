from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.GromacsTopFile")
def to_openmm_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from openmm.GromacsTopFile to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Parsed GROMACS topology with its provider inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Particle positions retained once in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str, default='all'
        Only the complete structure axis applies to a topology.

    Returns
    -------
    openmm.Topology
        Resulting object in openmm.Topology form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form._whole_reader import require_topology_only

    require_topology_only(
        structure_indices, method="openmm_GromacsTopFile.to_openmm_Topology"
    )

    from molsysmt.form.openmm_Topology._selection import retained_atoms
    from molsysmt.form.openmm_Topology.extract import extract

    from ._inventory import record_projection

    atoms = retained_atoms(item.topology, atom_indices, to_openmm_Topology)
    result = extract(item.topology, atom_indices=atoms, skip_digestion=True)
    record_projection(item, "openmm.Topology", result.getNumAtoms())
    return result
