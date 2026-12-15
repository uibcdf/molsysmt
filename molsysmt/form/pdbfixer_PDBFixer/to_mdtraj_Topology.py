from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
@dep_digest("mdtraj")
def to_mdtraj_Topology(item, atom_indices="all", skip_digestion=False):
    """Converting a PDBFixer atom inventory to an MDTraj topology.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Source of the OpenMM atom hierarchy and bonds.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions to retain once each, in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Topology
        Independent topology containing the retained atoms and their mutual bonds.

    Notes
    -----
    MDTraj's OpenMM importer carries atom names, elements, chain labels,
    integer residue numbers and represented bond types and orders. MolSysMT
    restores atom serials from OpenMM atom IDs and residue numbers from
    residue IDs. OpenMM residue insertion codes do not survive this export.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from pdbfixer import PDBFixer
    >>> molsys = PDBFixer(filename=str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> top = msm.convert(molsys, to_form="mdtraj.Topology", selection=[3, 1, 3])
    >>> expected = [list(molsys.topology.atoms())[i] for i in [1, 3]]
    >>> [(a.name, str(a.serial)) for a in top.atoms] == [(a.name, a.id) for a in expected]
    True

    .. versionadded:: 1.0.0
    """
    topology, _ = _topology_and_atom_indices(item, atom_indices)
    return topology


def _topology_and_atom_indices(item, atom_indices):
    """Return an MDTraj topology and its corresponding source coordinate rows."""
    from molsysmt.form.openmm_Topology.to_mdtraj_Topology import (
        to_mdtraj_Topology as from_openmm_topology,
    )

    from ._selection import retained_atoms

    retained = retained_atoms(item, atom_indices, to_mdtraj_Topology)
    topology = from_openmm_topology(
        item.topology, atom_indices=retained, skip_digestion=True
    )
    return topology, retained
