from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from parmed.Structure to molsysmt.Topology.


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
        Stable inventory in source order with distinct contiguous chain runs.
        The selected groups retain their numbers and boundaries. Insertion
        codes and mechanical assignments are absent from this projection.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms

    from ._projection import record_projection
    from ._read_native import read_native

    atoms = retained_atoms(item, atom_indices, to_molsysmt_Topology, provider="parmed")
    result = read_native(item, atom_indices=atoms, skip_digestion=True).topology
    record_projection(item, atoms, "molsysmt.Topology")
    return result
