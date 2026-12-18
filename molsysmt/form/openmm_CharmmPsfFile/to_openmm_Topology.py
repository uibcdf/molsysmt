from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.CharmmPsfFile")
def to_openmm_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openmm.CharmmPsfFile to openmm.Topology.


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
    openmm.Topology
        Selected inventory without PSF partial charges, force-field labels or masses.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.extract import extract

    from ._projection import record_read

    topology = extract(item.topology, atom_indices=atom_indices, skip_digestion=True)
    record_read(item, "openmm.Topology", topology.getNumAtoms())
    return topology
