from molsysmt._private.argdigest import arg_digest
from molsysmt._private.resident_inventory import retained_atoms


@arg_digest(form="openff.Topology")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openff.Topology to molsysmt.Topology.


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
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from ._read_native import read_native

    atoms = retained_atoms(item, atom_indices, to_molsysmt_Topology, provider="openff")
    return read_native(item, atom_indices=atoms, skip_digestion=True).topology
