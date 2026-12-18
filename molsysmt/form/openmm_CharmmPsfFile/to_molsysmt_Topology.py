from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.CharmmPsfFile")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openmm.CharmmPsfFile to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Selected inventory without PSF partial charges, force-field labels or masses.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_molsysmt_Topology import (
        to_molsysmt_Topology as openmm_Topology_to_molsysmt_Topology,
    )

    from ._projection import record_read

    topology = openmm_Topology_to_molsysmt_Topology(
        item.topology,
        atom_indices=atom_indices,
        get_missing_bonds=False,
        skip_digestion=True,
    )
    record_read(item, "molsysmt.Topology", topology.n_atoms)
    return topology
