"""Select the same source atoms for PDBFixer inventory and geometry conversions."""

from molsysmt._private.smonitor import ArgumentError

from ..openmm_Topology._selection import retained_atoms as retained_atoms


def selected_coordinates(item, retained, caller):
    """Return a single coordinate structure in the source length unit."""
    from molsysmt.form.openmm_Modeller.get_structural_attributes import (
        _coordinates_quantity,
    )

    check_positions(item, caller)
    return _coordinates_quantity(item, retained, "all")


def check_positions(item, caller):
    """Require the same number of sites for the pose and its topology."""
    if item.positions is None or len(item.positions) != item.topology.getNumAtoms():
        raise ArgumentError(
            "positions",
            caller=caller,
            message=f"The number of {type(item).__name__} positions must match the source topology.",
        )
