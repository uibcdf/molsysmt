from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Topology")
def to_string_amino_acids_1(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openmm.Topology to string:amino_acids_1.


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
    string:amino_acids_1
        Resulting object in string:amino_acids_1 form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_Topology.to_string_amino_acids_1 import (
        to_string_amino_acids_1 as molsysmt_Topology_to_string_amino_acids_1,
    )

    from ._selection import retained_atoms
    from .to_molsysmt_Topology import to_molsysmt_Topology

    retained = retained_atoms(item, atom_indices, to_string_amino_acids_1)
    topology = to_molsysmt_Topology(
        item, atom_indices=retained, get_missing_bonds=False, skip_digestion=True
    )
    return molsysmt_Topology_to_string_amino_acids_1(topology, skip_digestion=True)
