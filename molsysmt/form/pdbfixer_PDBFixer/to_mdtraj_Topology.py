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
    integer residue numbers and represented bond types and orders. It leaves
    atom serials unset and does not carry OpenMM residue insertion codes.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from pdbfixer import PDBFixer
    >>> molsys = PDBFixer(filename=str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> top = msm.convert(molsys, to_form="mdtraj.Topology", selection=[3, 1, 3])
    >>> [atom.name for atom in top.atoms] == [list(molsys.topology.atoms())[i].name for i in [1, 3]]
    True

    .. versionadded:: 1.0.0
    """
    topology, _ = _topology_and_atom_indices(item, atom_indices)
    return topology


def _topology_and_atom_indices(item, atom_indices):
    """Return an MDTraj topology and its corresponding source coordinate rows."""
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_element_indices
    from molsysmt.form.openmm_Topology.to_mdtraj_Topology import (
        to_mdtraj_Topology as from_openmm_topology,
    )

    if atom_indices is None:
        raise ArgumentError(
            "atom_indices",
            caller=to_mdtraj_Topology,
            message="Supply atom positions, an empty selection, or 'all'.",
        )
    retained = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        to_mdtraj_Topology,
        count_getter=lambda _: item.topology.getNumAtoms(),
    )
    if not is_all(retained):
        retained = sorted(set(retained))
    topology = from_openmm_topology(
        item.topology, atom_indices=retained, skip_digestion=True
    )
    return topology, retained
