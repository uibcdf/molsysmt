from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
@dep_digest("mdtraj")
@dep_digest("openmm")
def to_mdtraj_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from parmed.Structure to mdtraj.Topology.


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
    mdtraj.Topology
        Selected hierarchy, serials, formal charges and covalent bonds.
        Use the conversion report to check omitted relationships.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms

    atoms = retained_atoms(item, atom_indices, to_mdtraj_Topology, provider="parmed")
    return _selected_mdtraj(item, atoms)


def _selected_mdtraj(item, atoms):
    from molsysmt._private.variables import is_all

    from ..openmm_Topology.to_mdtraj_Topology import _selected_topology as export
    from .to_openmm_Topology import _selected_topology

    topology = export(_selected_topology(item, atoms, target="mdtraj.Topology"), "all")
    selected = item.atoms if is_all(atoms) else (item.atoms[i] for i in atoms)
    groups = dict.fromkeys(atom.residue for atom in selected)
    for group, residue in zip(groups, topology.residues, strict=True):
        residue.segment_id = group.segid or ""
    return topology
