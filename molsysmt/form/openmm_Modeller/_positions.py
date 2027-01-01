"""Read and edit the positions of a single OpenMM pose on its complete inventory."""

from molsysmt._private.smonitor import ArgumentError
from molsysmt.form._resident_edits import destinations as _destinations


def check_positions(item, caller):
    """Require the same number of sites for the pose and its topology."""
    if item.positions is None or len(item.positions) != item.topology.getNumAtoms():
        raise ArgumentError(
            "positions",
            caller=caller,
            message=f"The number of {type(item).__name__} positions must match the source topology.",
        )


def assign_positions(item, indices, structure_indices, value, caller):
    """Validate both axes and stage a detached replacement in the source unit."""
    import numpy as np
    from openmm import unit

    from molsysmt import pyunitwizard as puw

    check_positions(item, caller)
    rows = _destinations(structure_indices, 1, "structure_indices")
    atoms = _destinations(indices, item.topology.getNumAtoms(), "indices")
    if not len(rows) or not len(atoms):
        return

    length = item.positions.unit
    xyz = None if value is None else np.asarray(puw.get_value(value, to_unit=length))
    if xyz is None or xyz.shape != (1, len(atoms), 3) or not np.isfinite(xyz).all():
        raise ArgumentError(
            "value",
            caller=caller,
            message=f"Supply finite coordinates of shape (1, {len(atoms)}, 3).",
        )
    updated = np.array(item.positions.value_in_unit(length), dtype=float, copy=True)
    if updated.shape != (item.topology.getNumAtoms(), 3):
        raise ArgumentError(
            "positions",
            caller=caller,
            message="OpenMM positions must have shape (n_atoms, 3).",
        )
    updated[atoms] = xyz[0]
    item.positions = unit.Quantity(updated, length)
