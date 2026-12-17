"""Converting an OpenFF molecule to a native atom inventory."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.resident_inventory import retained_atoms


@arg_digest(form="openff.Molecule")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openff.Molecule to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        OpenFF Molecule supplying local atom indices, names and elements.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions. Each selected atom appears once in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Stable inventory. Use MolSys to keep chemistry and partial charges.


    .. versionadded:: 1.0.0
    """

    from ._hierarchy import record_hierarchy
    from ._read_native import read_native

    atoms = retained_atoms(item, atom_indices, to_molsysmt_Topology, provider="openff")
    topology = read_native(item, atom_indices=atoms, skip_digestion=True).topology
    record_hierarchy(topology)
    return topology
