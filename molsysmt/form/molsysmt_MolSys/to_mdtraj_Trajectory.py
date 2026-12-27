from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest


@signal(tags=["conversion"])
@arg_digest(form="molsysmt.MolSys")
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
    Converting from molsysmt.MolSys to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    chemical_state : str or int, default='reference'
        Use the reference state, an explicit state index or 'structure'.
        The latter requires one known state shared by the selected structures.
        The state supplies both bonds and formal charges.

    Returns
    -------
    mdtraj.Trajectory
        Resulting object in mdtraj.Trajectory form.


    .. versionadded:: 1.0.0
    """

    from mdtraj.core.trajectory import Trajectory as mdtraj_Trajectory

    from molsysmt import pyunitwizard as puw

    from . import get_box_from_system, get_coordinates_from_atom, get_time_from_system
    from .extract import extract
    from .to_mdtraj_Topology import to_mdtraj_Topology

    item = extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )

    tmp_item_topology = to_mdtraj_Topology(
        item, atom_indices="all", chemical_state=chemical_state, skip_digestion=True
    )

    box = get_box_from_system(item, structure_indices="all", skip_digestion=True)

    tmp_coordinates = get_coordinates_from_atom(
        item, indices="all", structure_indices="all", skip_digestion=True
    )
    tmp_coordinates = puw.get_value(tmp_coordinates, to_unit="nm")

    tmp_time = get_time_from_system(item, structure_indices="all", skip_digestion=True)
    if tmp_time is not None:
        tmp_time = puw.get_value(tmp_time, to_unit="ps").copy()

    tmp_item = mdtraj_Trajectory(tmp_coordinates, tmp_item_topology, tmp_time)
    if box is not None:
        # Export the cell before the reporting getters round angles in radians.
        from molsysmt.form.mdtraj_Trajectory.set import set_box_to_system

        set_box_to_system(tmp_item, value=box)

    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        record_conversion_result(
            "mdtraj_native_projection",
            velocities_omitted=item.structures.velocities is not None
            and tmp_item.n_frames > 0,
            time_source="native_time"
            if tmp_time is not None
            else "output_structure_index",
        )

    return tmp_item
