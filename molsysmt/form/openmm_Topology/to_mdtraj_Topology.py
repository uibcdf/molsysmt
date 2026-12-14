from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Topology")
@dep_digest("mdtraj")
def to_mdtraj_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openmm.Topology to mdtraj.Topology.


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
        Selected topology in source order. Atom IDs become serials and residue
        IDs become sequence labels. Canonical integer labels become integers.
        Other labels retain their spelling.


    .. versionadded:: 1.0.0
    """

    from ._selection import retained_atoms

    return _selected_topology(
        item, retained_atoms(item, atom_indices, to_mdtraj_Topology)
    )


def _identifier(label):
    """Keep an integer where the spelling survives a round trip."""
    if label is None:
        return None
    try:
        number = int(label)
    except ValueError:
        return label
    return number if str(number) == str(label) else label


def _selected_topology(item, atom_indices):
    """Restore the source labels omitted or renumbered by MDTraj."""
    from mdtraj import Topology

    from molsysmt._recorda import captures_outputs, record_conversion_result

    from .extract import extract

    selected = extract(
        item, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    result = Topology.from_openmm(selected)
    for source, atom in zip(selected.atoms(), result.atoms, strict=True):
        atom.serial = _identifier(source.id)
    for source, group in zip(selected.residues(), result.residues, strict=True):
        group.resSeq = _identifier(source.id)
    if captures_outputs():
        record_conversion_result(
            "mdtraj_topology",
            engine="mdtraj.Topology.from_openmm",
            serial_source="atom.id",
            resseq_source="residue.id",
            n_atoms=result.n_atoms,
            n_groups=result.n_residues,
        )
    return result
