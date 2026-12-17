"""Read OpenFF molecular assignments on the global atom axis."""

from collections.abc import Mapping
from numbers import Integral

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest.argument._quantity_parsing import charge_magnitude
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all


def _molecules(item):
    start = 0
    for molecule in getattr(item, "molecules", (item,)):
        yield start, molecule
        start += molecule.n_atoms


def atom_map(molecule):
    """Read local positions and positive labels, without parsing serialized text."""
    mapping = molecule.properties.get("atom_map", {})
    if not isinstance(mapping, Mapping) or any(
        isinstance(i, bool)
        or not isinstance(i, Integral)
        or not 0 <= i < molecule.n_atoms
        or isinstance(label, bool)
        or not isinstance(label, Integral)
        or not 0 < label <= 2147483647
        for i, label in mapping.items()
    ):
        raise StructuralInconsistencyError(
            reason="OpenFF atom_map must map valid atom positions to positive integer atom map numbers"
        )
    return mapping


def selected_assignments(item, retained):
    """Report selected source fields without materializing a native system."""
    from ._hierarchy import atom_parents

    fields = set()
    for start, molecule in _molecules(item):
        labels = molecule.properties.get("atom_map", {})
        for local, atom in enumerate(molecule.atoms):
            if retained is not None and start + local not in retained:
                continue
            if labels and (not isinstance(labels, Mapping) or local in labels):
                fields.add("atom_map")
            if molecule.partial_charges is not None:
                fields.add("partial_charge")
            chain, number, name, insertion = atom_parents(atom)
            if chain is not None:
                fields.add("chain_id")
            if number is not None and name is not None:
                fields.add("group")
            if insertion is not None:
                fields.add("insertion_code")
            if (name is None) != (number is None):
                fields.add("residue_number" if name is None else "residue_name")
    return fields


def _in_elementary_charge(charges):
    try:
        return np.asarray(charge_magnitude(charges), dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise StructuralInconsistencyError(
            reason="OpenFF charges must have numeric values with electric charge units"
        ) from exc


def formal_charge_value(atom):
    if atom.formal_charge is None:
        return None
    value = _in_elementary_charge(atom.formal_charge)
    if (
        value.ndim != 0
        or not np.isfinite(value)
        or not -32768 <= value <= 32767
        or value != int(value)
    ):
        raise StructuralInconsistencyError(
            reason="OpenFF formal charges must be integer counts of elementary charge in the native Int16 range"
        )
    return int(value)


def molecule_charges(molecule):
    """Validate a single assigned block before native import or RDKit export."""
    charges = molecule.partial_charges
    if charges is None:
        return None
    block = _in_elementary_charge(charges)
    if block.shape != (molecule.n_atoms,) or not np.isfinite(block).all():
        raise StructuralInconsistencyError(
            reason="OpenFF must supply one finite partial charge per atom of an assigned molecule"
        )
    return block


def _partial_charges(item, indices):
    """Leave unassigned molecules missing and detach the result from OpenFF."""
    values = None
    for start, molecule in _molecules(item):
        block = molecule_charges(molecule)
        if block is not None:
            if values is None:
                values = np.full(item.n_atoms, np.nan)
            values[start : start + molecule.n_atoms] = block
    if values is None or is_all(indices):
        return values
    return values[indices]


def partial_charge_quantity(item, indices):
    values = _partial_charges(item, indices)
    if values is None:
        return None
    return puw.quantity(values, "elementary_charge", standardized=True)


def native_mechanics(item, atom_indices):
    """Import only the supplied charges, independently of formal charges."""
    from .._charge_import import mechanics_from_charges

    count = item.n_atoms if is_all(atom_indices) else len(atom_indices)
    return mechanics_from_charges(
        _partial_charges(item, atom_indices), count, "openff_partial_charges"
    )
