from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.GroTrajectoryFile")
@dep_digest("mdtraj")
def to_mdtraj_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Extracting the shared topology of a GRO reader.

    Parameters
    ----------
    item : mdtraj.GroTrajectoryFile
        Open reader with a topology matching its atom count.
    atom_indices : array-like or str, default='all'
        Source atom positions. Repeated positions are retained once in
        topology order.
    structure_indices : array-like or str, default='all'
        Structure selection has no effect on the shared topology.
    skip_digestion : bool, default=False
        Whether to skip argument validation.

    Returns
    -------
    mdtraj.Topology
        Independent copy with selected labels and the retained provider graph.
        The reader stays open at its original position.

    Examples
    --------
    >>> import molsysmt as msm
    >>> path = msm.systems["rhodopsin"]["md_1u19.gro"]
    >>> with msm.convert(path, to_form="mdtraj.GroTrajectoryFile") as reader:
    ...     to_mdtraj_Topology(reader, atom_indices=[2, 0, 2]).n_atoms
    2

    .. versionadded:: 1.0.0
    """
    from molsysmt._recorda import captures_outputs, record_conversion_result

    from ..mdtraj_Topology._selection import retained_atoms
    from ..mdtraj_Topology.extract import extract
    from .get_topological_attributes import _topology

    topology = _topology(item)
    atoms = retained_atoms(topology, atom_indices, to_mdtraj_Topology)
    result = extract(topology, atom_indices=atoms, skip_digestion=True)
    if captures_outputs():
        record_conversion_result(
            "mdtraj_gro_topology",
            source="reader_topology",
            source_bonds=topology.n_bonds,
            retained_bonds=result.n_bonds,
            coordinates_read=False,
        )
    return result
