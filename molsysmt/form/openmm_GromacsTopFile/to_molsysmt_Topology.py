from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.GromacsTopFile")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from openmm.GromacsTopFile to molsysmt.Topology.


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
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form._whole_reader import require_topology_only

    require_topology_only(
        structure_indices, method="openmm_GromacsTopFile.to_molsysmt_Topology"
    )

    from ._inventory import read_native

    return read_native(item, atom_indices, structure_indices, topology_only=True)
