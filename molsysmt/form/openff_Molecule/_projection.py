"""Preserving OpenFF graphs while selecting their conformers."""

from molsysmt._private.variables import is_all

COMPLETE_ATOM_INVENTORY = (
    "Direct OpenFF conversion requires the complete atom inventory in source order."
)
SINGLE_MOLECULE = "Direct OpenFF conversion requires a topology containing exactly one OpenFF Molecule."


def has_full_atom_axis(atom_indices, n_atoms):
    """Checking whether the requested indices preserve the inventory exactly."""
    return is_all(atom_indices) or (
        atom_indices is not None and list(atom_indices) == list(range(n_atoms))
    )


def single_molecule(topology):
    """Finding the sole supported molecule within an OpenFF topology."""
    from .is_form import is_form

    if topology.n_molecules != 1:
        return None
    molecule = next(iter(topology.molecules))
    return molecule if is_form(molecule) else None


def select_conformers(molecule, structure_indices, *, copy_if_all):
    """Selecting conformers without reinterpreting OpenFF chemical properties."""
    from copy import deepcopy

    if is_all(structure_indices):
        return deepcopy(molecule) if copy_if_all else molecule

    result = deepcopy(molecule)
    conformers = result.conformers
    result.clear_conformers()
    if conformers is not None and structure_indices is not None:
        for index in structure_indices:
            result.add_conformer(conformers[index].copy())
    return result
