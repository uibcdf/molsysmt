"""Select the same source atoms for PDBFixer inventory and geometry conversions."""

from ..openmm_Modeller._positions import check_positions as check_positions
from ..openmm_Topology._selection import retained_atoms as retained_atoms


def selected_coordinates(item, retained, caller):
    """Return a single coordinate structure in the source length unit."""
    from molsysmt.form.openmm_Modeller.get_structural_attributes import (
        _coordinates_quantity,
    )

    check_positions(item, caller)
    return _coordinates_quantity(item, retained, "all")
