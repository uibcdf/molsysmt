"""Select unique atoms in the order of a resident topology."""

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def retained_atoms(item, indices, caller, *, provider):
    from molsysmt.basic._index_validation import validate_element_indices

    if indices is None:
        raise ArgumentError(
            "atom_indices",
            caller=caller,
            message="Supply atom positions, an empty selection, or 'all'.",
        )
    topology = (
        item if provider in {"parmed", "openff"} else getattr(item, "topology", item)
    )
    if provider == "parmed":
        n_atoms = len(item.atoms)
    elif provider == "openmm":
        n_atoms = topology.getNumAtoms()
    else:
        n_atoms = topology.n_atoms
    indices = validate_element_indices(
        topology,
        indices,
        "atom",
        "atom_indices",
        caller,
        count_getter=lambda _: n_atoms,
    )
    atoms = indices if is_all(indices) else sorted(set(indices))
    record_inventory(provider, atoms, n_atoms)
    return atoms


def record_inventory(provider, atoms, n_atoms):
    """Keep the source axis when later builders receive a projected topology."""
    from molsysmt._recorda import (
        _recorded_indices,
        captures_outputs,
        record_conversion_result,
    )

    if captures_outputs():
        record_conversion_result(
            f"{provider}_inventory",
            # A delegated builder may request all atoms of a projected topology.
            # Keep the source positions from the outer conversion.
            overwrite=not is_all(atoms),
            source_atom_indices=_recorded_indices(atoms),
            n_atoms=n_atoms if is_all(atoms) else len(atoms),
            order="unique_in_topology_order",
        )
