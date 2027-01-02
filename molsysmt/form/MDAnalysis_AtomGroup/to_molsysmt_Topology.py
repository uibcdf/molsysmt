from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.AtomGroup")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from MDAnalysis.AtomGroup to molsysmt.Topology.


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
        One row per retained parent atom in parent order.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._private.variables import is_all
    from molsysmt.form.MDAnalysis_Universe.to_molsysmt_Topology import (
        to_molsysmt_Topology as MDAnalysis_Universe_to_molsysmt_Topology,
    )

    # Get the indices of the atoms in the AtomGroup relative to the Universe
    indices = item.indices

    if not is_all(atom_indices):
        indices = indices[atom_indices]

    indices = retained_atoms(
        item.universe._topology, indices, to_molsysmt_Topology, provider="mdanalysis"
    )
    tmp_item = MDAnalysis_Universe_to_molsysmt_Topology(
        item.universe, atom_indices=indices, skip_digestion=True
    )

    return tmp_item
