"""Read OpenFF molecular assignments on the global atom axis."""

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


def selected_assignments(item, selection, syntax):
    """Check for selected map labels and charges without reading charge arrays."""
    from molsysmt.basic import select

    retained = (
        None
        if is_all(selection)
        else set(select(item, selection=selection, syntax=syntax, skip_digestion=True))
    )
    mapped = charged = False
    for start, molecule in _molecules(item):
        labels = molecule.properties.get("atom_map")
        if labels and not mapped:
            mapped = retained is None or any(start + i in retained for i in labels)
        if molecule.partial_charges is not None and not charged:
            charged = retained is None or any(
                i in retained for i in range(start, start + molecule.n_atoms)
            )
        if mapped and charged:
            break
    return mapped, charged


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


def _partial_charges(item, indices):
    """Leave unassigned molecules missing and detach the result from OpenFF."""
    values = None
    for start, molecule in _molecules(item):
        charges = molecule.partial_charges
        if charges is not None:
            block = _in_elementary_charge(charges)
            if block.shape != (molecule.n_atoms,) or not np.isfinite(block).all():
                raise StructuralInconsistencyError(
                    reason="OpenFF must supply one finite partial charge per atom of an assigned molecule"
                )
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
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.native import MolecularMechanics

    values = _partial_charges(item, atom_indices)
    assigned = 0 if values is None else int(np.count_nonzero(np.isfinite(values)))
    mechanics = MolecularMechanics(partial_charge=values if assigned else None)
    if captures_outputs():
        from molsysmt._private.mechanical_identity import float64_sha256

        count = item.n_atoms if is_all(atom_indices) else len(atom_indices)
        record_conversion_result(
            "openff_partial_charges",
            n_assigned=assigned,
            n_missing=count - assigned,
            unit="elementary_charge",
            values_sha256=float64_sha256(values) if assigned else None,
        )
    return mechanics
