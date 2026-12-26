from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
@dep_digest("openmm")
def to_openmm_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from string:pdb_text to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Source PDB text.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atoms to keep once in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The topology is shared by all PDB models. No coordinates are returned.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        Resulting object in openmm.Topology form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.file_pdb._openmm_models import read_openmm
    from molsysmt.form.openmm_PDBFile.to_openmm_Topology import (
        to_openmm_Topology as as_topology,
    )

    reader, atoms, _ = read_openmm(
        item, atom_indices, [], to_openmm_Topology, text=True
    )
    return as_topology(reader, atom_indices=atoms, skip_digestion=True)
