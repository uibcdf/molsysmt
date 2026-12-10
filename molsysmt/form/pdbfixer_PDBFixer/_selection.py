"""Select the same source atoms for PDBFixer inventory and geometry conversions."""

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def retained_atoms(item, indices, caller):
    from molsysmt.basic._index_validation import validate_element_indices

    if indices is None:
        raise ArgumentError(
            "atom_indices",
            caller=caller,
            message="Supply atom positions, an empty selection, or 'all'.",
        )
    topology = getattr(item, "topology", item)
    indices = validate_element_indices(
        topology,
        indices,
        "atom",
        "atom_indices",
        caller,
        count_getter=lambda _: topology.getNumAtoms(),
    )
    return indices if is_all(indices) else sorted(set(indices))


def selected_coordinates(item, retained, caller):
    """Return a single coordinate structure in the source length unit."""
    from molsysmt.form.openmm_Modeller.get_structural_attributes import (
        _coordinates_quantity,
    )

    if len(item.positions) != item.topology.getNumAtoms():
        raise ArgumentError(
            "positions",
            caller=caller,
            message=f"The number of {type(item).__name__} positions must match the source topology.",
        )
    return _coordinates_quantity(item, retained, "all")
