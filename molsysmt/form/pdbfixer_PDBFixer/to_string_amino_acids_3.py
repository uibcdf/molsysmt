from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_string_amino_acids_3(item, atom_indices="all", skip_digestion=False):
    """
    Converting from pdbfixer.PDBFixer to string:amino_acids_3.


    Parameters
    ----------
    item : molecular system
        PDBFixer model supplying the OpenMM atom and residue inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions. Each represented amino-acid group contributes once.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:amino_acids_3
        Resulting object in string:amino_acids_3 form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_Topology.to_string_amino_acids_3 import (
        to_string_amino_acids_3 as topology_to_sequence,
    )
    from molsysmt.form.openmm_Topology.to_molsysmt_Topology import to_molsysmt_Topology

    topology = to_molsysmt_Topology(
        item.topology,
        atom_indices=atom_indices,
        get_missing_bonds=False,
        skip_digestion=True,
    )
    return topology_to_sequence(topology, skip_digestion=True)
