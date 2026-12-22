from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
@dep_digest("mdtraj")
def to_mdtraj_Trajectory(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    chemical_state="reference",
):
    """
    Converting from mdtraj.HDF5TrajectoryFile to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include in stored topology order. Repeated
        indices select one copy of the stored atom.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include, retaining order and repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    chemical_state : str or int, default='reference'
        Select the embedded topology's only state. Index 0 selects it
        explicitly. 'structure' requires at least one selected structure.

    Returns
    -------
    mdtraj.Trajectory
        Resulting object in mdtraj.Trajectory form.

    Notes
    -----
    The resident object carries coordinates, an available cell and time.
    It has no storage for velocities, temperature or stored energies.
    When the file omits time, MDTraj uses source structure positions.
    Public conversion reports identify omitted fields and synthesized time.
    Use native Structures or H5MSM to preserve the stored observations.
    Without an embedded topology, the returned trajectory keeps only its
    positional atom axis. Explicit numeric atom selections are still supported.

    .. versionadded:: 1.0.0
    """

    import numpy as np
    from mdtraj import Trajectory, __version__, join

    from molsysmt._private.argdigest.argument.chemical_state import (
        digest_chemical_state,
    )
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt.basic._index_validation import validate_element_indices
    from molsysmt.form._mdtraj_file import structure_runs

    from ._selection import atom_query, inventory, trajectory_field_projection

    has_topology = "topology" in item.root
    n_atoms = item.root.coordinates.shape[1]
    atoms, read_atoms = atom_indices, None
    if not is_all(atom_indices):
        if not has_topology:
            atoms = np.unique(
                validate_element_indices(
                    None,
                    atom_indices,
                    "atom",
                    "atom_indices",
                    to_mdtraj_Trajectory,
                    count_getter=lambda _: n_atoms,
                )
            )
        else:
            _, atoms = inventory(item, atom_indices, to_mdtraj_Trajectory)
        read_atoms, _ = atom_query(atoms, n_atoms)
    runs, unique_indices, output_order = structure_runs(
        item, structure_indices, to_mdtraj_Trajectory
    )
    state = digest_chemical_state(chemical_state, caller=__name__)
    if state != "reference" and (
        not has_topology
        or state not in (0, "structure")
        or (state == "structure" and not runs)
    ):
        raise StructuralInconsistencyError(
            reason="The requested chemical state cannot be supplied by the selected HDF5 trajectory and its embedded topology.",
            caller=__name__,
        )
    position = item.tell()
    try:
        batches = []
        for start, count in runs or [(0, 0)]:
            item.seek(start)
            if has_topology:
                batch = item.read_as_traj(n_frames=count, atom_indices=read_atoms)
            elif count:
                fields = item.read(n_frames=count, atom_indices=read_atoms)
                batch = Trajectory(
                    xyz=fields.coordinates,
                    topology=None,
                    time=fields.time,
                    unitcell_lengths=fields.cell_lengths,
                    unitcell_angles=fields.cell_angles,
                )
            else:
                width = n_atoms if read_atoms is None else len(read_atoms)
                batch = Trajectory(
                    xyz=np.empty((0, width, 3), dtype=np.float32), topology=None
                )
            batches.append(batch)
        trajectory = (
            batches[0] if len(batches) == 1 else join(batches, check_topology=False)
        )
        if unique_indices is not None and not hasattr(item.root, "time"):
            # A full MDTraj read synthesizes times from source positions.
            trajectory.time = unique_indices
        if output_order is not None:
            trajectory = trajectory.slice(output_order, copy=False)
        if not is_all(atoms) and len(atoms) == 0:
            trajectory = trajectory.atom_slice(np.empty(0, dtype=np.intp))
    finally:
        item.seek(position)

    from molsysmt._recorda import (
        _recorded_indices,
        captures_outputs,
        record_conversion_result,
    )

    if captures_outputs():
        omitted, time_source = trajectory_field_projection(item, bool(runs))
        record_conversion_result(
            "hdf5_trajectory",
            engine="mdtraj",
            engine_version=__version__,
            source_intervals=len(runs),
            output_structures=trajectory.n_frames,
            output_atoms=trajectory.n_atoms,
            source_atom_indices=_recorded_indices(atoms),
            omitted_fields=omitted,
            time_source=time_source,
        )
        record_conversion_result(
            "chemical_state_projection",
            requested=state,
            chemical_state_index=0 if has_topology else None,
            n_chemical_states=int(has_topology),
        )
    return trajectory
