"""Project a Simulation's declared atom inventory and its current coordinates together."""

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all


def check_particle_count(item, caller):
    if item.topology.getNumAtoms() != item.context.getSystem().getNumParticles():
        raise StructuralInconsistencyError(
            reason="Simulation topology and Context particle counts differ.",
            caller=caller,
        )


def selected_pose(item, atom_indices, structure_indices, caller):
    from ..openmm_Context._runtime import require_one_pose
    from ..openmm_State._snapshot import record_snapshot
    from ..openmm_Topology._selection import retained_atoms
    from ..openmm_Topology.extract import extract

    require_one_pose(item, structure_indices, caller)
    check_particle_count(item, caller)
    atoms = retained_atoms(item.topology, atom_indices, caller)
    topology = extract(item.topology, atom_indices=atoms, skip_digestion=True)
    state = item.context.getState(getPositions=True)
    positions = state.getPositions(asNumpy=True)
    if not is_all(atoms):
        positions = positions[atoms]
    topology.setPeriodicBoxVectors(state.getPeriodicBoxVectors())
    record_snapshot(state, coordinates=True, velocities=False, cell=True)
    return topology, positions
